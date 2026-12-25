"""Structure-aware parser for Hegel's *Grundlinien der Philosophie des
Rechts* (German, zeno.org Werke text) — typed §-chunks.

zeno.org's HTML carries § headings (in h4/h5/h6) that the generic
``chapter`` splitter ignores, but it flattens every paragraph to
``<p class="zenoPLm4n0">`` with no cue for where a numbered § proposition
ends and its *Anmerkung* (Remark) begins, injects "Buchempfehlung" ad
cruft (``class="empf"``), and **omits the Zusätze (Additions) entirely**.

The §§ are NOT in monotonic document order: each § appears multiple times
across the heading hierarchy (a TOC-style listing plus the body), but only
one occurrence is content-bearing. So we accumulate prose paragraphs *by §
number* and emit in numeric order:

* Per §, the first prose paragraph is the **main** proposition and the
  rest is the **Remark**. Validated heuristic: 97% agreement with the
  Cambridge English edition's explicit markup, *zero false negatives*; the
  ~3% error is a multi-paragraph main whose tail is over-typed as Remark.
* The **Additions** are spliced from the Gans/Werke OCR appendix
  (``data/hegel/pr_de_zusaetze.txt``, see ``download_hegel_zusaetze.py``),
  attached by their explicit "Zusatz zu § N" header.
* Hegel's **Vorrede** (Owl-of-Minerva passage) is captured as front matter
  so the §-only pass doesn't drop it.

German-native section locators ("§N Anmerkung" / "§N Zusatz"); the
``block_type`` machine value stays the canonical ``remark`` / ``addition``.
See ``docs/block-structure-remediation-plan.md`` (Phase 2).
"""

from __future__ import annotations

import dataclasses
import re
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

from ..corpus_works import CorpusWork
from ..tei import Chunk, _make_chunk_id, _norm_text

# NB: `bs4` is imported lazily inside split_hegel_pr_de (see there). It's an
# `[hegel]`-extra dependency; a module-top import would make `minerva serve`
# (which imports the whole corpus pipeline) crash anywhere the extra isn't
# installed, e.g. the CI base venv.

_SECTION_RE = re.compile(r"§\s*(\d{1,3})")
_PAGE_MARKER_RE = re.compile(r"\[\d+\]")
# Optional leading sequence number ("4. ") is consumed so it isn't left
# dangling on the *previous* Addition's body when we slice between headers.
_ZUSATZ_HDR_RE = re.compile(r"(?:\d{1,3}\.\s*)?Zusatz\s+zu\s+§\s*(\d{1,3})\s*\.?", re.I)
_ZUSAETZE_FILE = "pr_de_zusaetze.txt"


def _is_prose(el) -> bool:
    css = " ".join(el.get("class", []))
    if "empf" in css:  # zeno.org "Buchempfehlung" affiliate cruft
        return False
    return "zenopl" in css.lower()


#: German coordinating words that a suspended hyphen stands before:
#: `An- und Fürsichsein`, `Zivil- oder Strafrecht`. The hyphen there is an
#: Ergänzungsstrich holding the place of the shared tail, not a line break,
#: and fusing it produces an unsearchable non-word out of two real ones.
_DE_SUSPENDED_TAIL = r"und|oder|bzw|beziehungsweise|bis|sowie|noch"

#: De-hyphenate a line break, and only a line break. Two guards, both
#: needed and neither sufficient alone (#496):
#:
#: * the hyphen must be attached to a word on its left, so a spaced dash
#:   between two terms (`Recht - Moralität`) is left intact rather than
#:   silently eaten;
#: * the continuation must not be a coordinating word, so a suspended
#:   compound survives as two words.
#:
#: The audit recommended only the first, which is why its "safe variant
#: exists at `split_stephanus_de.py:114`" does not fix this: a suspended
#: compound satisfies `(\w)-\s+(\w)` exactly as readily.
#:
#: Measured over `data/hegel/pr_de_zusaetze.txt`, the file this function
#: processes: 747 hyphen-plus-whitespace-plus-word occurrences, of which
#: 742 are ordinary continuations and 5 are followed by a conjunction --
#: and those 5 are precisely the fused tokens that reached the corpus
#: (`Anund`, `Zivilund`, `durchund`, `geistund`, `rechtund`).
_DE_HYPHENATE_RE = re.compile(rf"(\w)-\s+(?!(?:{_DE_SUSPENDED_TAIL})\b)(\w)")


def _clean_ocr(s: str) -> str:
    # Google Books watermark, once per scanned page — 104 of them in the
    # Gans appendix. The pattern used to spell the word out
    # (`Googl?e?k?`), which is why 8 chunks still carried it: the OCR
    # renders it differently almost every time — `Googk`, `Google`,
    # `Goos.`, `Go^k`, `Ggjogk`, `VjOOQIC`, `VjOOQ IC`. Match whatever
    # single token follows instead (plus the stray `IC` that `VjOOQ`
    # splits into), since in this file the phrase is never anything but
    # the watermark (#401).
    s = re.sub(r"Digitized\s+by\s+\S{1,10}(?:\s+IC\b)?", " ", s, flags=re.I)
    s = re.sub(r"\bZu\s+§\s*[\d.\- ]+", " ", s)  # running page headers ("Zu § 1-4.")
    s = _DE_HYPHENATE_RE.sub(r"\1\2", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


#: Where the Gans appendix stops being Hegel. After the last Addition the
#: scan continues into the editor's textual notes, a name index, a subject
#: index, the printer's colophon and — the scan being a library copy — a
#: circulation slip. All of it was glued onto the final Addition: `§339
#: Zusatz` measured 16,498 characters of which **501 are Hegel** (#401).
#: That is #385's shape, one work and one language over, and splitting the
#: chunk would only have produced several index chunks instead of one.
_BACK_MATTER_RE = re.compile(r"Zur\s+Feststellung\s+des\s+Textes")


def _load_zusaetze(path: Path) -> dict[int, str]:
    """Map § number → cleaned Addition text from the Gans OCR appendix."""
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8", errors="replace")
    cut = _BACK_MATTER_RE.search(text)
    if cut is not None:
        text = text[: cut.start()]
    hits = list(_ZUSATZ_HDR_RE.finditer(text))
    out: dict[int, str] = {}
    for i, m in enumerate(hits):
        sec = int(m.group(1))
        if sec in out:  # first occurrence wins
            continue
        end = hits[i + 1].start() if i + 1 < len(hits) else len(text)
        body = _clean_ocr(text[m.end() : end])
        if body:
            out[sec] = body
    return out


def _chunk(
    work: CorpusWork,
    path: Path,
    *,
    section: str,
    book: str | None,
    block_type: str | None,
    paragraphs: list[str],
) -> Chunk | None:
    text = "\n\n".join(p for p in (_norm_text(t) for t in paragraphs) if p)
    if not text:
        return None
    chunk_id = _make_chunk_id(path.name, work.title, work.lang, book or "", section, "", text[:120])
    return Chunk(
        chunk_id=chunk_id,
        corpus=work.corpus,
        author=work.author,
        work=work.title,
        lang=work.lang,
        section=section,
        book=book,
        page=None,
        speaker=None,
        text=text,
        source_file=path.name,
        translator=work.translator,
        edition_year=work.edition_year,
        citation_system=work.citation_system,
        block_type=block_type,
    )


def _prose_text(el, txt: str) -> str:
    """The paragraph's text without page markers; empty when it is not prose."""

    return _PAGE_MARKER_RE.sub("", txt).strip() if _is_prose(el) else ""


@dataclasses.dataclass
class _Position:
    """Where the document walk stands: inside a §, inside a front-matter
    piece, or in neither."""

    front_headings: set[str]
    section: int | None = None
    front: str | None = None
    front_idx: int = 0

    def enter_heading(self, txt: str) -> None:
        m = _SECTION_RE.search(txt)
        if m and txt.strip().startswith("§"):
            self.section = int(m.group(1))
        elif self.section is None and txt.lower() in self.front_headings:
            self.front = txt
            self.front_idx = 0
        elif self.section is None:
            self.front = None


def _section_chunks(
    work: CorpusWork, path: Path, n: int, paras: list[str], addition: str | None
) -> Iterator[Chunk]:
    """One § — main, Remark, then Addition."""

    typed = [
        (f"§{n}", None, paras[:1]),
        (f"§{n} Anmerkung", "remark", paras[1:]),
        (f"§{n} Zusatz", "addition", [] if addition is None else [addition]),
    ]
    for section, block_type, paragraphs in typed:
        # `_chunk` returns None for a part this § does not have.
        chunk = _chunk(
            work, path, section=section, book=None, block_type=block_type, paragraphs=paragraphs
        )
        if chunk is not None:
            yield chunk


def split_hegel_pr_de(path: Path, work: CorpusWork) -> Iterator[Chunk]:
    try:
        from bs4 import BeautifulSoup  # type: ignore[import-untyped]
    except ImportError as exc:
        from ..corpus_extract import IngestDepsMissing

        raise IngestDepsMissing(
            "HTML ingest requires `beautifulsoup4`. Install with `pip install -e '.[hegel]'`."
        ) from exc

    additions = _load_zusaetze(path.parent / _ZUSAETZE_FILE)
    at = _Position(front_headings={h.lower() for h in work.front_matter_headings})
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "html.parser")

    by_section: dict[int, list[str]] = defaultdict(list)

    # Pass 1: accumulate prose by § number (handles the duplicate, out-of-
    # order TOC headings — only one occurrence per § carries prose). Front
    # matter (Vorrede) is yielded as encountered, ahead of the §§.
    for el in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p"]):
        txt = el.get_text(" ", strip=True)
        if el.name != "p":
            at.enter_heading(txt)
            continue
        body = _prose_text(el, txt)
        if not body:
            continue
        if at.section is not None:
            by_section[at.section].append(body)
        elif at.front is not None:
            at.front_idx += 1
            chunk = _chunk(
                work,
                path,
                section=f"{at.front}, ¶{at.front_idx}",
                book=at.front,
                block_type=None,
                paragraphs=[body],
            )
            if chunk is not None:
                yield chunk

    # Pass 2: emit §§ in numeric order — main, Remark, then Addition.
    for n in sorted(set(by_section) | set(additions)):
        yield from _section_chunks(work, path, n, by_section.get(n, []), additions.get(n))
