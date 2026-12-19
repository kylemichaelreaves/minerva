"""Shared HTTP fetch helper for the Perseus per-author download scripts."""

from __future__ import annotations

import argparse
import time
import urllib.error
from collections.abc import Callable, Mapping
from pathlib import Path
from urllib.parse import quote

from _download import USER_AGENT, FailureAccumulator, fetch_bytes_with_retry


def doc_id(num_suffix: str) -> str:
    """``"0045"`` → ``Perseus:text:1999.01.0045``. A full id (other series
    than ``1999.01``, e.g. Lucretius's ``1999.02``) passes through."""
    if num_suffix.startswith("Perseus:"):
        return num_suffix
    return f"Perseus:text:1999.01.{num_suffix}"


def download_one(
    *,
    base_url: str,
    doc: str,
    dest: Path,
    user_agent: str,
    retries: int = 12,
    timeout: float = 180,
) -> None:
    """Fetch one Perseus dltext URL with retries on transient failures."""

    url = f"{base_url}?doc={quote(doc, safe='')}"
    data = fetch_bytes_with_retry(
        url,
        timeout=timeout,
        retries=retries,
        user_agent=user_agent,
        extra_headers={
            "Accept": "application/xml,text/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            # Some caches/WAFs behave better when the referer is the project site.
            "Referer": "https://www.perseus.tufts.edu/",
        },
        backoff_initial=5.0,
        backoff_max=120.0,
    )
    dest.write_bytes(data)


def _fetch_one(
    *,
    download_one_fn: Callable[..., None],
    base_url: str,
    doc: str,
    path: Path,
    user_agent: str,
    skip_existing: bool,
    failures: FailureAccumulator,
) -> bool:
    """Download one dltext item, recording (not raising) a per-item failure.

    Returns whether the caller's pacing delay should still apply — true
    on a skip or a success, false on a recorded failure (matching the
    per-script behaviour this was extracted from).
    """

    if skip_existing and path.is_file() and path.stat().st_size > 0:
        print("  skip (already exists)")
        return True
    try:
        download_one_fn(base_url=base_url, doc=doc, dest=path, user_agent=user_agent)
    except urllib.error.HTTPError as e:
        failures.record(path.name, f"HTTP {e.code}: {e.reason}")
        return False
    except urllib.error.URLError as e:
        failures.record(path.name, f"URL error: {e.reason}")
        return False
    return True


def run_dltext_batches(
    *,
    base_url: str,
    batches: list[tuple[str, list[tuple[str, str]]]],
    out: Path,
    filename: Callable[[str], str],
    delay: float,
    user_agent: str,
    skip_existing: bool,
    download_one_fn: Callable[..., None],
    unit: str = "works",
) -> int:
    """Download every ``(suffix, stem)`` pair across ``batches``, isolating
    per-item HTTP failures so one dead work doesn't abort the rest (#452).

    ``download_one_fn`` is passed in rather than called directly so tests
    can monkeypatch a script's own module-level ``download_one`` and have
    it take effect here.  Returns the process exit code.
    """

    total = sum(len(vols) for _, vols in batches)
    n = 0
    failures = FailureAccumulator()
    for label, vols in batches:
        print(f"=== {label} ({len(vols)} {unit}) ===")
        for suffix, stem in vols:
            n += 1
            doc = doc_id(suffix)
            path = out / filename(stem)
            print(f"[{n}/{total}] {doc} -> {path.name}")
            ok = _fetch_one(
                download_one_fn=download_one_fn,
                base_url=base_url,
                doc=doc,
                path=path,
                user_agent=user_agent,
                skip_existing=skip_existing,
                failures=failures,
            )
            if ok and n < total:
                time.sleep(delay)
        print()

    print(f"Done. Wrote {total} file(s) under {out.resolve()}")
    return failures.exit_code()


# Default identity for scripts that don't override USER_AGENT.
DEFAULT_USER_AGENT = USER_AGENT

PERSEUS_DLTEXT = "https://www.perseus.tufts.edu/hopper/dltext"
PERSEUS_USER_AGENT = (
    "perseus-corpus-fetch/1.0 (+personal research; respects Perseus terms; contact: local user)"
)

Bundle = tuple[str, list[tuple[str, str]]]


def dltext_main(
    *,
    description: str | None,
    bundles: Mapping[str, Bundle],
    default_lang: str,
    default_out: Path,
    filename: Callable[[str], str],
    download_one_fn: Callable[..., None],
    user_agent: str = PERSEUS_USER_AGENT,
    delay: float = 1.5,
    unit: str = "works",
) -> int:
    """The whole ``main()`` of a Perseus dltext downloader (#957).

    ``bundles`` maps each ``--lang`` choice to ``(label, [(id, stem), ...])``;
    ``--lang both`` takes every bundle, in the order given. ``id`` is a
    ``1999.01`` suffix or a full ``Perseus:text:`` id. ``download_one_fn`` is
    the calling script's own ``download_one``, passed through so a test can
    monkeypatch it there. Returns the process exit code.
    """

    ap = argparse.ArgumentParser(description=description)
    ap.add_argument(
        "--lang",
        choices=(*bundles, "both"),
        default=default_lang,
        help=f"Which texts to download (default: {default_lang}).",
    )
    ap.add_argument("--out", type=Path, default=default_out, help="Output directory for XML files.")
    ap.add_argument(
        "--delay",
        type=float,
        default=delay,
        help=f"Seconds to sleep between HTTP requests (default: {delay}).",
    )
    ap.add_argument(
        "--user-agent", default=user_agent, help="User-Agent header sent with each request."
    )
    ap.add_argument(
        "--skip-existing",
        action="store_true",
        help="Skip download if destination file already exists and is non-empty.",
    )
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    chosen = list(bundles) if args.lang == "both" else [args.lang]
    return run_dltext_batches(
        base_url=PERSEUS_DLTEXT,
        batches=[bundles[lang] for lang in chosen],
        out=args.out,
        filename=filename,
        delay=args.delay,
        user_agent=args.user_agent,
        skip_existing=args.skip_existing,
        download_one_fn=download_one_fn,
        unit=unit,
    )
