"""Structure-aware parser for Spinoza's *Ethica* (Latin, thelatinlibrary.com).

Unlike the flat ``ethica.txt`` (one merged chunk per proposition — statement
+ demonstration + scholium + corollary fused), the Latin Library edition
labels the full geometric apparatus inline, so we can split each proposition
into its parts and, crucially, separate the **Scholia** (where Spinoza's
philosophy lives) as their own retrievable, citable units.

The five Part pages (``ethica_ll_<N>.html``) are HTML: each logical unit is a
``<p>`` led by a bold label. Headers (DEFINITIONES / AXIOMATA / POSTULATA /
AFFECTUUM DEFINITIONES / APPENDIX) set a numbering context under which bare
``I .`` / ``II .`` items fall; PROPOSITIO opens a proposition carrying
DEMONSTRATIO / ALITER (alt. demonstration) / SCHOLIUM / COROLLARIUM;
EXPLICATIO attaches to the preceding definition; Part IV's APPENDIX is a run
of CAPUT chapters.

Locators match the corpus convention (``split_spinoza``): ``E I, P7``,
``E I, P7 Dem.``, ``E I, P7 Schol.``, ``E I, Def. 1``, ``E I, App.``. Only
SCHOLIUM / EXPLICATIO get ``block_type='remark'`` (authorial elaboration set
apart from the formal argument); everything else is body. All of it is
Spinoza's own words — nothing is excluded from retrieval.
"""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Iterator
from pathlib import Path

from ..corpus_works import CorpusWork
from ..sources._roman import roman_to_int
from ..tei import Chunk, _make_chunk_id, _norm_text

_PART_RE = re.compile(r"_(\d)\.html?$", re.I)
_ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V"}
_NUM_ITEM_RE = re.compile(r"^([IVXLC]+)\s*\.\s+(.*)", re.S)
_LABEL_RE = re.compile(
    r"^(PROPOSITIO|DEMONSTRATIO|SCHOLIUM|COROLLARIUM|COROLLARIA|ALITER|EXPLICATIO|"
    r"LEMMA|CAPUT|POSTULATUM|DEFINITIO|AXIOMA)\b\.?\s*([IVXLC]+|\d+)?\s*[:.]?\s*(.*)",
    re.S | re.I,
)
# PRÆFATIO / PRAEFATIO opener — anchored so it never catches "PROPOSITIO"
# (which also starts "PR" and whose affect-heavy bodies often contain the
# substring "fatio"). Part IV lost 65 of 73 propositions to that bug.
_PRAEF_RE = re.compile(r"^PR[AÆ]E?FATIO\b", re.I)
# Section-context headers (no chunk of their own — they set the numbering
# mode for the bare "I ." items that follow). Note: only the PLURAL forms
# are headers; the SINGULAR "AXIOMA: <content>" (Part IV) is a labelled item
# handled via _LABEL_RE, so it isn't listed here.
_HEADERS = {
    "DEFINITIONES": "def",
    "AXIOMATA": "axiom",
    "POSTULATA": "postulate",
    "AFFECTUUM DEFINITIONES": "affectdef",
}


def _label_number(tok: str | None) -> int | None:
    r"""A label's number group → int, or None when there isn't one.

    `_LABEL_RE`'s group is Roman **or** arabic (``[IVXLC]+|\d+``), and
    this module used to feed both to a local Roman converter that
    scored unknown characters as 0 (#509). Every digit is outside the
    Roman alphabet, so "PROPOSITIO 14" read as 0 — which mislabelled
    the item as ``E I, P0`` *and* detached its apparatus, because the
    `if cur_prop` tests below treat 0 as "no proposition yet" and fall
    back to the part-level ``E I, Dem.``. The shared converter
    (:func:`minerva.sources._roman.roman_to_int`) is strict and returns
    None for anything non-Roman, so the arabic branch needs its own
    `int()` path rather than a more tolerant numeral parser.

    None means "no usable number"; every caller already handles that by
    continuing its own sequence, which is what a missing token did.
    """

    if tok is None:
        return None
    if tok.isdigit():
        return int(tok) or None
    return roman_to_int(tok)


def _is_banner(t: str) -> bool:
    # Part title / divider lines that aren't content.
    if t.startswith(("SPINOZAE ETHICA", "PARS ", "FINIS")):
        return True
    # All-caps short line with no sentence punctuation (e.g. "DE DEO").
    return len(t) < 40 and t == t.upper() and "." not in t and ":" not in t


def _is_site_chrome(t: str) -> bool:
    # thelatinlibrary.com page chrome trails the final unit of each part
    # ("Neo-Latin", "The Latin Library", "The Classics Page") with no label
    # to flush it, so it would otherwise append to the last chunk.
    low = t.lower()
    return "the latin library" in low or "the classics page" in low or low == "neo-latin"


def _header_mode(t: str) -> str | None:
    upper = t.upper()
    return next((v for h, v in _HEADERS.items() if upper.startswith(h)), None)


def _opens_unit(t: str) -> bool:
    return bool(
        _LABEL_RE.match(t)
        or _NUM_ITEM_RE.match(t)
        or t.upper().startswith("APPENDIX")
        or _PRAEF_RE.match(t)
    )


@dataclasses.dataclass
class _Unit:
    """A labelled unit whose continuation paragraphs are still arriving."""

    section: str
    parts: list[str]
    block_type: str | None = None


# Proposition apparatus: label → (locator suffix, counter kind, block_type).
_APPARATUS = {
    "DEMONSTRATIO": ("Dem.", "DEMONSTRATIO", None),
    "ALITER": ("Dem. (alt.)", "ALITER", None),
    "SCHOLIUM": ("Schol.", "S", "remark"),
    "COROLLARIUM": ("Cor.", "C", None),
    "COROLLARIA": ("Cor.", "C", None),
}
# Labels cited by the number token exactly as printed.
_AS_PRINTED = {"LEMMA": "Lemma", "CAPUT": "App.", "POSTULATUM": "Post."}
# Locator word for a bare "I ." item, by the section mode it falls under.
_ITEM_WORDS = {
    "def": "Def.",
    "axiom": "Ax.",
    "postulate": "Post.",
    "affectdef": "Aff. Def.",
    "appendix": "App.",
}


@dataclasses.dataclass
class _PartState:
    """The numbering context of one Part, as its units are opened in order."""

    roman: str
    mode: str | None  # def|axiom|postulate|affectdef|appendix
    cur_prop: int | None = None
    cur_def: int | None = None
    cur_aff: int | None = None  # current AFFECTUUM-DEFINITIONES item (Part III)
    last_num: int = 0  # last bare "I ." ordinal seen (to detect a def→axiom reset)
    # (prop/def key, kind) -> count
    sub_counts: dict[tuple[str, str], int] = dataclasses.field(default_factory=dict)

    def open_unit(self, t: str) -> _Unit | None:
        """The unit a structural line opens (see `_opens_unit`)."""

        if t.upper().startswith("APPENDIX"):
            self.mode = "appendix"
            body = t[len("APPENDIX"):].lstrip(" .:")
            return _Unit(f"E {self.roman}, App.", [body] if body else [])
        if _PRAEF_RE.match(t):  # PRÆFATIO / PRAEFATIO
            self.mode = None
            return _Unit(f"E {self.roman}, Praef.", [_PRAEF_RE.sub("", t).lstrip(" .:")])
        lab = _LABEL_RE.match(t)
        if lab:
            return self._open_labelled(lab.group(1).upper(), lab.group(2), lab.group(3))
        num = _NUM_ITEM_RE.match(t)
        n = _label_number(num.group(1)) if num else None
        if num is None or n is None:  # pragma: no cover — _NUM_ITEM_RE is [IVXLC]+ only
            return None
        return self._open_item(n, num.group(2))

    def _open_labelled(self, kind: str, n_tok: str | None, body: str) -> _Unit:
        if kind in _APPARATUS:
            return self._open_apparatus(kind, body)
        if kind in _AS_PRINTED:
            return _Unit(f"E {self.roman}, {_AS_PRINTED[kind]} {n_tok or '?'}", [body])
        if kind == "PROPOSITIO":
            n_prop = _label_number(n_tok)
            self.cur_prop = n_prop if n_prop is not None else (self.cur_prop or 0) + 1
            return _Unit(f"E {self.roman}, P{self.cur_prop}", [body])
        if kind == "EXPLICATIO":
            return self._open_explicatio(body)
        if kind == "DEFINITIO":
            n_def = _label_number(n_tok)
            self.cur_def = n_def if n_def is not None else (self.cur_def or 0) + 1
            return _Unit(f"E {self.roman}, Def. {self.cur_def}", [body])
        # Singular "AXIOMA[ I] : <content>" — Part IV's lone axiom, and
        # Part II's physical-digression axioms about bodies ("AXIOMA I/II"
        # after 2p13). Number sequentially per part; tag the digression
        # set (which appears after propositions begin) so it doesn't
        # collide with the main axioms.
        n_ax = self._count(self.roman, "AX")
        return _Unit(f"E {self.roman}, Ax. {n_ax}{self._digression_tag()}", [body])

    def _open_apparatus(self, kind: str, body: str) -> _Unit:
        abbr, counter, block_type = _APPARATUS[kind]
        prop = f"P{self.cur_prop} " if self.cur_prop else ""
        base = f"E {self.roman}, {prop}{abbr}"
        return _Unit(self._numbered(f"P{self.cur_prop}", counter, base), [body], block_type)

    def _open_explicatio(self, body: str) -> _Unit:
        if self.mode == "affectdef" and self.cur_aff:
            anchor = f"Aff. Def. {self.cur_aff}"
        elif self.mode == "def" and self.cur_def:
            anchor = f"Def. {self.cur_def}"
        else:
            anchor = "expl."
        base = f"E {self.roman}, {anchor} Expl."
        return _Unit(self._numbered(anchor, "EX", base), [body], "remark")

    def _open_item(self, n: int, body: str) -> _Unit:
        # Part I has no AXIOMATA header: when the bare numbering resets
        # (… VII, VIII → I) while still in seeded def-mode, the axioms
        # have begun.
        if self.mode == "def" and n <= self.last_num:
            self.mode = "axiom"
        self.last_num = n
        if self.mode == "def":
            self.cur_def = n
        elif self.mode == "affectdef":
            self.cur_aff = n
        if self.mode is None:
            # Numbered item with no active section context — keep as body
            # under the part so nothing is dropped.
            return _Unit(f"E {self.roman}, {n}", [body])
        # Part II's physical digression (after 2p13) restarts axiom
        # numbering for its axioms about bodies; tag them so they don't
        # collide with the main axioms, which precede all propositions.
        tag = self._digression_tag() if self.mode == "axiom" else ""
        return _Unit(f"E {self.roman}, {_ITEM_WORDS[self.mode]} {n}{tag}", [body])

    def _digression_tag(self) -> str:
        return " (Lem.)" if self.cur_prop is not None else ""

    def _count(self, key: str, kind: str) -> int:
        self.sub_counts[(key, kind)] = self.sub_counts.get((key, kind), 0) + 1
        return self.sub_counts[(key, kind)]

    def _numbered(self, key: str, kind: str, base: str) -> str:
        """``base``, with a number from the second of its kind on."""

        k = self._count(key, kind)
        return base if k == 1 else f"{base} {k}"


def _unit_chunks(work: CorpusWork, path: Path, book: str, unit: _Unit | None) -> Iterator[Chunk]:
    """The finished unit's chunk; nothing when there is no unit or no text."""

    if unit is None:
        return
    text = _norm_text("\n\n".join(unit.parts))
    if not text:
        return
    section = unit.section
    chunk_id = _make_chunk_id(path.name, work.title, work.lang, book, section, "", text[:120])
    yield Chunk(
        chunk_id=chunk_id, corpus=work.corpus, author=work.author, work=work.title,
        lang=work.lang, section=section, book=book, page=None, speaker=None, text=text,
        source_file=path.name, translator=work.translator, edition_year=work.edition_year,
        citation_system=work.citation_system, block_type=unit.block_type,
    )


def _part_soup(path: Path):
    try:
        from bs4 import BeautifulSoup, FeatureNotFound  # type: ignore[import-untyped]
    except ImportError as exc:
        from ..corpus_extract import IngestDepsMissing

        raise IngestDepsMissing(
            "HTML ingest requires `beautifulsoup4`. Install with `pip install -e '.[hegel]'`."
        ) from exc

    html = path.read_text(encoding="latin-1", errors="replace")
    # Parts II–V from thelatinlibrary.com NEVER close their <p> tags, so the
    # lenient ``html.parser`` nests them 200+ deep and ``get_text`` on each
    # returns all descendant text (90 KB "paragraphs"). The ``lxml`` builder
    # follows the HTML5 spec (a <p> auto-closes at the next <p>), yielding flat
    # sibling paragraphs. Fall back to ``html.parser`` only if lxml is absent.
    try:
        return BeautifulSoup(html, "lxml")
    except FeatureNotFound as exc:
        # This used to catch bare `Exception` and fall back to
        # `html.parser`, which the comment above describes as producing
        # 90 KB pseudo-paragraphs. Measured on the real sources, that is
        # not an exaggeration -- longest paragraph, lxml vs html.parser:
        # Part II 3,422 vs 90,420; Part III 6,771 vs 116,783; Part IV
        # 4,312 vs 118,273. Part I is identical either way, exactly as
        # the comment predicts, which is what makes the damage easy to
        # miss on a spot check.
        #
        # `lxml` is declared only under the `hegel` extra, so an install
        # that omits it took the lossy branch and said nothing. Refuse
        # instead, the way this function already refuses a missing
        # `beautifulsoup4` -- a dependency whose absence silently
        # corrupts the output is not optional (#497).
        from ..corpus_extract import IngestDepsMissing

        raise IngestDepsMissing(
            "Spinoza Ethica ingest requires the `lxml` HTML builder: Parts II-V "
            "never close their <p> tags, and html.parser nests them into 90 KB "
            "pseudo-paragraphs. Install with `pip install -e '.[hegel]'`."
        ) from exc


def _paragraphs(soup) -> Iterator[str]:
    """The page's non-empty paragraphs, whitespace-collapsed, without chrome."""

    for p in soup.find_all("p"):
        t = re.sub(r"\s+", " ", p.get_text(" ", strip=True)).strip()
        if t and not _is_site_chrome(t):
            yield t


def split_spinoza_ethica(path: Path, work: CorpusWork) -> Iterator[Chunk]:
    soup = _part_soup(path)
    m = _PART_RE.search(path.name)
    part = int(m.group(1)) if m else 1
    roman = _ROMAN.get(part, str(part))
    book = f"Ethica {roman}"

    # Part I omits the DEFINITIONES / AXIOMATA section headers entirely — its
    # eight definitions then seven axioms start straight in as "I ." items —
    # so we seed def-mode and flip to axiom-mode when the numbering resets.
    state = _PartState(roman, mode="def" if part == 1 else None)
    pending: _Unit | None = None

    for t in _paragraphs(soup):
        header_mode = _header_mode(t)
        if header_mode is not None:
            yield from _unit_chunks(work, path, book, pending)
            pending = None
            state.mode = header_mode
            continue

        if not _opens_unit(t):
            # Unlabeled continuation paragraph — append to the current unit.
            # Banner / part-title lines (short all-caps, no punctuation) are
            # skipped — but ONLY when they aren't a structural
            # header/label/numbered item.
            if pending is not None and not _is_banner(t):
                pending.parts.append(t)
            # else: stray pre-content line; ignore.
            continue

        unit = state.open_unit(t)
        if unit is not None:
            yield from _unit_chunks(work, path, book, pending)
            pending = unit

    yield from _unit_chunks(work, path, book, pending)
