"""Shared download primitives for the ``perseus/download_*.py`` family.

Phase 5 of the 2026-05-30 ingestion-bottleneck remediation II plan
extracts what was previously duplicated across ~40 scripts:

* ``USER_AGENT`` — single declared identity for our bulk fetches.
* :func:`fetch_with_retry` — GET with exponential backoff over the
  HTTP error codes worth retrying (408 / 425 / 429 / 5xx) and the
  URL-level errors (connection-reset, DNS timeout).
* :class:`RateLimiter` — per-host token bucket so the parallel
  fetcher cannot DDOS a source even with many worker threads.
* :func:`fetch_parallel` — thread-pool wrapper that pulls a list of
  URLs concurrently, applying the rate limiter per host.

Threads — not processes — because ``urllib.request.urlopen`` releases
the GIL while blocked on the socket. Each downloader script is
I/O-bound (bytes off the wire, then a single ``str.decode`` call);
the GIL is released long enough that 4–8 threads keep the connection
pool busy without the per-process memory cost.
"""

from __future__ import annotations

import argparse
import http.client
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from threading import Lock

USER_AGENT = "minerva-research/1.0 (local research; one-shot bulk fetch with delays)"

# HTTP status codes worth retrying. 408/425/429 are server-side
# "slow down / try again later"; 5xx is server transient. The full
# 5xx range is included so a 504 Gateway Timeout from a CDN doesn't
# need a per-call exception in the script that imports us.
_RETRY_CODES: frozenset[int] = frozenset({408, 425, 429, 500, 502, 503, 504})


def _get_valid_body(
    req: urllib.request.Request,
    *,
    timeout: float,
    min_bytes: int,
    reject_markers: tuple[str, ...],
) -> bytes:
    """One GET; ``RuntimeError`` for a body that is too short or carries a reject marker."""

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if min_bytes and len(data) < min_bytes:
        raise RuntimeError(f"response too small ({len(data)} bytes < {min_bytes})")
    if reject_markers:
        text = data.decode("utf-8", errors="replace")
        for marker in reject_markers:
            if marker in text:
                raise RuntimeError(f"response rejected: found marker {marker!r}")
    return data


def _retry_reason(exc: Exception) -> str | None:
    """What the retry line says went wrong; ``None`` for an HTTP code not worth retrying."""

    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}" if exc.code in _RETRY_CODES else None
    if isinstance(exc, urllib.error.URLError):
        return f"URL error {exc.reason!r}"
    if isinstance(exc, http.client.IncompleteRead):
        return f"IncompleteRead ({getattr(exc, 'partial', None)} bytes)"
    # urllib wraps a failure in URLError only while it opens the
    # connection. A timeout or reset during `resp.read()` arrives bare,
    # and used to escape on the first attempt (#780).
    return f"{type(exc).__name__} during read"


def fetch_bytes_with_retry(
    url: str,
    *,
    timeout: float = 30,
    retries: int = 8,
    user_agent: str = USER_AGENT,
    extra_headers: Mapping[str, str] | None = None,
    backoff_initial: float = 2.0,
    backoff_max: float = 60.0,
    min_bytes: int = 0,
    reject_markers: tuple[str, ...] = (),
) -> bytes:
    """GET ``url`` with capped exponential backoff on transient errors.

    Returns raw response bytes. Non-retryable HTTP errors (404, 403,
    …) propagate immediately. Retries on 408/425/429/5xx, ``URLError``,
    ``IncompleteRead`` (common on large TEI/HTML payloads), and a timeout or
    connection reset raised while reading the body.

    ``extra_headers`` are merged with ``User-Agent`` — use for Perseus
    ``Referer``, Wikisource ``Accept``, etc.

    When ``min_bytes`` is set, responses shorter than that threshold
    raise ``RuntimeError`` (guards parking-page / empty-body traps).
    ``reject_markers`` are UTF-8 substrings that invalidate a body even
    when it passes the size gate — e.g. mlwerke.de's t-online stub.
    """

    headers = {"User-Agent": user_agent}
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    for attempt in range(retries):
        try:
            return _get_valid_body(
                req, timeout=timeout, min_bytes=min_bytes, reject_markers=reject_markers
            )
        except (
            urllib.error.URLError,
            http.client.IncompleteRead,
            TimeoutError,
            ConnectionError,
        ) as e:
            if attempt + 1 >= retries:
                raise
            reason = _retry_reason(e)
            if reason is None:
                raise
            wait = min(backoff_max, backoff_initial * (2**attempt))
            print(f"  {reason}; retry in {wait:.0f}s ({attempt + 1}/{retries})")
            time.sleep(wait)
    raise RuntimeError(  # pragma: no cover
        f"fetch_bytes_with_retry: exhausted {retries} retries for {url}"
    )


def fetch_with_retry(
    url: str,
    *,
    timeout: float = 30,
    retries: int = 8,
    encoding: str = "utf-8",
    user_agent: str = USER_AGENT,
    extra_headers: Mapping[str, str] | None = None,
    backoff_initial: float = 2.0,
    backoff_max: float = 60.0,
    min_bytes: int = 0,
    reject_markers: tuple[str, ...] = (),
) -> str:
    """GET ``url`` with retries; decode as ``encoding``.

    Pass ``"iso-8859-1"`` for zeno.org; default ``utf-8`` for PG /
    archive.org / Gallica.
    """

    data = fetch_bytes_with_retry(
        url,
        timeout=timeout,
        retries=retries,
        user_agent=user_agent,
        extra_headers=extra_headers,
        backoff_initial=backoff_initial,
        backoff_max=backoff_max,
        min_bytes=min_bytes,
        reject_markers=reject_markers,
    )
    return data.decode(encoding)


class RateLimiter:
    """Per-host minimum-interval enforcer.

    Calls to :meth:`acquire` for the same host return no sooner than
    ``min_interval`` seconds apart. Different hosts are independent —
    parallel downloads across e.g. zeno.org + archive.org don't
    serialize on each other.

    Thread-safe; the typical use is one shared ``RateLimiter``
    passed into :func:`fetch_parallel` so multiple workers respect
    the same per-host budget.

    The implementation is the dumbest possible thing that works for
    our scale: a per-host last-call timestamp under a lock. We're
    talking 10K-page-class crawls, not millions; contention on the
    lock is fine.
    """

    def __init__(self, min_interval: float = 1.0) -> None:
        self.min_interval = min_interval
        self._last: dict[str, float] = {}
        self._lock = Lock()

    def acquire(self, host: str) -> None:
        with self._lock:
            now = time.monotonic()
            last = self._last.get(host, 0.0)
            wait = (last + self.min_interval) - now
            if wait > 0:
                time.sleep(wait)
                now = time.monotonic()
            self._last[host] = now


#: What :func:`fetch_parallel` hands back as a URL's result rather than
#: raising: network and HTTP failures (``HTTPError`` and ``URLError`` are
#: ``OSError``s), and the ``RuntimeError`` :func:`fetch_with_retry` raises for
#: a body it rejects (``min_bytes`` / ``reject_markers``).
FETCH_ERRORS: tuple[type[Exception], ...] = (OSError, http.client.HTTPException, RuntimeError)


def fetch_parallel(
    urls: Iterable[str],
    *,
    jobs: int = 4,
    limiter: RateLimiter | None = None,
    encoding: str = "utf-8",
    timeout: float = 30,
    retries: int = 8,
    fetch: Callable[[str], str] | None = None,
) -> list[tuple[str, str | Exception]]:
    """Thread-pool fetch over ``urls``. Returns ``[(url, html | exc),
    ...]`` in INPUT order — callers can zip the result against the
    original list without re-correlating.

    Fetch errors (:data:`FETCH_ERRORS`) are returned, not raised, so one
    bad URL out of many doesn't kill the batch. The caller decides whether
    to retry, log, or surface to the user. Anything else is a bug and is
    raised from here: it used to come back as that URL's result, looking
    like a failed fetch (#780).

    ``fetch`` replaces the default :func:`fetch_with_retry` call (and
    with it ``encoding`` / ``timeout`` / ``retries``) — the seam
    ``_zeno.crawl`` uses to run its parallel path over an injected
    fetcher.
    """

    url_list = list(urls)
    results: list[tuple[str, str | Exception]] = [(u, RuntimeError("unassigned")) for u in url_list]

    def _one(idx: int, url: str) -> None:
        if limiter is not None:
            host = urllib.parse.urlsplit(url).netloc
            limiter.acquire(host)
        try:
            if fetch is not None:
                html = fetch(url)
            else:
                html = fetch_with_retry(
                    url,
                    timeout=timeout,
                    retries=retries,
                    encoding=encoding,
                )
            results[idx] = (url, html)
        except FETCH_ERRORS as exc:
            results[idx] = (url, exc)

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(_one, idx, url) for idx, url in enumerate(url_list)]
    # Read every future back: an exception `_one` did not catch is stored on
    # its future, and an unread future drops it silently, leaving that slot
    # at its "unassigned" placeholder.
    for future in futures:
        future.result()

    return results


# HTTP request headers shared by the HTML/REST scrapers. Identical
# across the Wikisource / Corpus Thomisticum / PG / githubusercontent
# downloaders — they all want HTML back and announce English.
HTML_HEADERS: dict[str, str] = {
    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def make_fetcher(
    *,
    timeout: float = 60,
    retries: int = 8,
) -> Callable[..., bytes]:
    """Return the ``_fetch(url, *, timeout=60, retries=8) -> bytes``
    callable that the HTML scrapers all duplicated verbatim.

    The returned callable fetches raw bytes with the canonical
    :data:`USER_AGENT`, :data:`HTML_HEADERS`, and the gentle
    5s→120s backoff the scrapers use against small academic sources.
    """

    def _fetch(url: str, *, timeout: float = timeout, retries: int = retries) -> bytes:
        return fetch_bytes_with_retry(
            url,
            timeout=timeout,
            retries=retries,
            user_agent=USER_AGENT,
            extra_headers=HTML_HEADERS,
            backoff_initial=5.0,
            backoff_max=120.0,
        )

    return _fetch


def run_single_download(
    *,
    description: str | None,
    banner: str,
    url: str,
    out: Path,
    filename: str,
    fetch: Callable[..., bytes],
) -> int:
    """The whole ``main()`` of a downloader that fetches one file (#957).

    Parses ``--url`` / ``--out`` / ``--skip-existing``, fetches with
    ``fetch``, and writes ``<out>/<filename>``. Returns the exit code: 1 on
    an HTTP error, with nothing written. ``fetch`` is the calling script's own
    module-level ``_fetch``, so a test can monkeypatch it there.
    """

    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--url", default=url)
    ap.add_argument("--out", type=Path, default=out)
    ap.add_argument("--skip-existing", action="store_true")
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    dest = args.out / filename
    if args.skip_existing and dest.is_file() and dest.stat().st_size > 0:
        print(f"skip (already exists): {dest}")
        return 0

    print(f"=== {banner} ===")
    print(f"GET {args.url}")
    try:
        data = fetch(args.url)
    except urllib.error.HTTPError as e:
        print(f"FAILED: HTTP {e.code} {e.reason}", file=sys.stderr)
        return 1
    dest.write_bytes(data)
    print(f"  wrote {dest.resolve()} ({len(data):,} bytes)")
    return 0


# HTML void elements: they have no end tag, so they must never move the
# skip-subtree depth counter. Getting this wrong loses the whole rest of
# the document — see `handle_starttag`.
_VOID_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)


class ParagraphExtractor(HTMLParser):
    """``HTMLParser`` that emits whitespace-collapsed paragraph strings.

    Text inside any tag in ``skip_tags`` (and its descendants) is
    dropped; an end-tag in ``break_end_tags`` flushes the accumulated
    buffer as one paragraph. When ``skip_class_tokens`` is given, any
    element whose ``class`` attribute contains one of those tokens is
    skipped along with its subtree — the class-aware variant the
    Wikisource / mlwerke scrapers use to drop editorial apparatus.

    ``skip_id_tokens`` does the same against the ``id`` attribute.
    Class tokens are not always enough: web.archive.org marks its
    injected toolbar with ``id="wm-ipp"`` / ``id="donato"`` and gives
    those elements no distinguishing class at all, so a class-only
    skip set cannot see the wrapper it was written to strip (#152).
    Passing either set enables the class/id-aware code path.
    """

    def __init__(
        self,
        *,
        skip_tags: Iterable[str] = (),
        break_end_tags: Iterable[str] = (),
        skip_class_tokens: Iterable[str] | None = None,
        skip_id_tokens: Iterable[str] | None = None,
    ) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_tags = frozenset(skip_tags)
        self._break_end_tags = frozenset(break_end_tags)
        self._skip_class_tokens = (
            frozenset(skip_class_tokens) if skip_class_tokens is not None else None
        )
        self._skip_id_tokens = frozenset(skip_id_tokens) if skip_id_tokens is not None else None
        # A STACK of open tag names, not a depth counter (#297). Real
        # pages are not well-formed and `HTMLParser` does not synthesise
        # the end tags a browser would, so counting `+1` per start and
        # `-1` per end desynchronises on the first stray end tag. On the
        # archived mlwerke pages a `</form>` and a `</table>` that had no
        # matching start unwound the counter to zero partway through
        # web.archive.org's toolbar, and four chrome paragraphs came out
        # with no error and no warning. With a stack an end tag closes
        # the innermost element of the same name and one that matches
        # nothing open is ignored — what a browser does.
        self._skip_stack: list[str] = []
        self._buf: list[str] = []
        self.paragraphs: list[str] = []

    @property
    def _attr_aware(self) -> bool:
        """True when a class or id skip set was supplied."""

        return self._skip_class_tokens is not None or self._skip_id_tokens is not None

    def _should_skip(self, attrs: list[tuple[str, str | None]]) -> bool:
        if not self._attr_aware:
            return False
        for name, value in attrs:
            if value is None:
                continue
            if name == "class":
                tokens = self._skip_class_tokens
            elif name == "id":
                tokens = self._skip_id_tokens
            else:
                continue
            if tokens is not None and any(tok in tokens for tok in value.split()):
                return True
        return False

    def _flush(self) -> None:
        text = " ".join("".join(self._buf).split()).strip()
        if text:
            self.paragraphs.append(text)
        self._buf.clear()

    def _open_skip(self, tag: str) -> None:
        # A void element has no end tag, so counting it would strand the
        # depth above zero and silently swallow every following
        # paragraph. `<br/>` survives only because HTMLParser routes the
        # self-closed form through handle_startendtag (start *and* end);
        # the bare `<br>` old-school sources emit does not.
        if tag not in _VOID_TAGS:
            self._skip_stack.append(tag)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        inside_skip = self._attr_aware and bool(self._skip_stack)
        if inside_skip or tag in self._skip_tags or self._should_skip(attrs):
            self._open_skip(tag)
            return
        breaks = tag == "p" if self._attr_aware else tag in self._break_end_tags
        if breaks:
            self._flush()

    def _close_skip(self, tag: str) -> None:
        """Close the innermost open ``tag`` inside the current skip,
        dropping any unclosed descendants with it.

        An end tag naming nothing on the stack is dropped: a browser
        ignores it, and treating it as one level of unwind is what let
        the wayback toolbar's ``</form>`` end a ``<div>`` skip. Truncating
        rather than popping one entry is the other half — ``<div
        class=chrome><span><p>junk</div>`` has to end the skip on
        ``</div>`` even though two descendants were never closed, and
        popping one would leave the skip open over the rest of the
        document.
        """

        for i in range(len(self._skip_stack) - 1, -1, -1):
            if self._skip_stack[i] == tag:
                del self._skip_stack[i:]
                return

    def handle_endtag(self, tag: str) -> None:
        # Symmetry with handle_starttag: a void element was never pushed,
        # so it must not pop. HTMLParser synthesises this call for the
        # self-closed `<br/>` form via handle_startendtag, and unwinding
        # here would end the skip one level early and leak the very
        # chrome we are inside.
        if tag in _VOID_TAGS:
            return
        if self._skip_stack:
            self._close_skip(tag)
            return
        if self._attr_aware:
            if tag in self._break_end_tags:
                self._flush()
            return
        if tag in self._skip_tags:
            return
        if tag in self._break_end_tags:
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._skip_stack:
            return
        self._buf.append(data)

    def close(self) -> None:  # type: ignore[override]
        super().close()
        self._flush()


def render_chunks(chunks: list[tuple[str, str]]) -> str:
    """Emit ``(marker, body)`` chunks in the canonical raw-text shape::

        [MARKER]
        <body>

        [MARKER]
        <body>

    Each marker sits on its own line (the corpus splitters anchor on
    ``^[MARKER]$``), separated from the next chunk by a blank line.
    """

    pieces: list[str] = []
    for marker, body in chunks:
        pieces.extend((marker, "", body))
    return "\n".join(pieces).strip() + "\n"


class ChunkBuilder:
    """Builds the ``(marker, body)`` list :func:`render_chunks` takes, one
    paragraph at a time.

    :meth:`open` closes the chunk before it. A chunk that collected no
    text is dropped, and so is text added while no chunk is open.
    """

    def __init__(self) -> None:
        self.chunks: list[tuple[str, str]] = []
        self._marker: str | None = None
        self._body: list[str] = []

    def open(self, marker: str | None, text: str = "") -> None:
        """Start the chunk ``marker``; ``None`` starts no chunk."""

        if self._marker is not None:
            body = " ".join(self._body).strip()
            if body:
                self.chunks.append((self._marker, body))
        self._marker = marker
        self._body = [text]

    def add(self, text: str) -> None:
        if self._marker is not None:
            self._body.append(text)

    def close(self) -> None:
        self.open(None)


class FailureAccumulator:
    """Collects per-item failures inside a batch loop and turns them
    into a summary and a process exit code.

    PR #315 wrote this shape inline for one script after a lost work
    exited 0 with no trace but a line in the middle of a long log
    (#300); #316 found eleven more with the same gap and this is the
    shared version, so a `main()` call site is three lines instead of
    a hand-written copy of the block.
    """

    def __init__(self) -> None:
        self._failures: list[tuple[str, str]] = []

    def __len__(self) -> int:
        return len(self._failures)

    def record(self, label: str, reason: str) -> None:
        print(f"  [SKIPPED] {label}: {reason}")
        self._failures.append((label, reason))

    def exit_code(self) -> int:
        """Print a summary (only if anything failed) and return the
        exit code the caller's `main()` should return."""

        if not self._failures:
            return 0
        print(f"\n=== {len(self._failures)} ITEM(S) NOT WRITTEN ===")
        for label, reason in self._failures:
            print(f"  {label}: {reason}")
        return 1


_ROMAN_DIGIT = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def roman_to_int(s: str) -> int | None:
    """Subtractive-rule Roman numeral → int; ``None`` on non-Roman input.

    Used in heading scans where the surrounding context is already
    known to be numeric; never trusted blind.
    """

    if not s:
        return None
    s = s.upper()
    if any(ch not in _ROMAN_DIGIT for ch in s):
        return None
    total = 0
    prev = 0
    for ch in reversed(s):
        v = _ROMAN_DIGIT[ch]
        if v < prev:
            total -= v
        else:
            total += v
        prev = v
    return total


__all__ = [
    "HTML_HEADERS",
    "USER_AGENT",
    "ParagraphExtractor",
    "RateLimiter",
    "fetch_bytes_with_retry",
    "fetch_parallel",
    "fetch_with_retry",
    "make_fetcher",
    "render_chunks",
    "roman_to_int",
]
