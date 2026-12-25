"""Language-routed lemmatizer for the glossary importer.

Used by ``minerva terms lemmatize`` (and `glossary_import`) to convert
a chunk of text into ``(surface, start, end, lemma)`` tuples that the
importer joins against ``terms.lemma`` to find term occurrences
mechanically.

Routing
-------

* ``deu`` → spaCy ``de_core_news_sm``. Stable, ~95 % accuracy on
  modern German; still acceptable on Hegel/Kant German.
* ``grc`` → spaCy ``grc_dep_web_sm`` (LatinCy / Patrick Burns), with
  Stanza ``grc`` as fallback if the model isn't installed. LatinCy
  was trained on AGLDT+PROIEL+Perseus and scores 97.4% lemma accuracy
  on UD grc-PROIEL dev (Stanza: 89.8%), while running ~5× faster.
* ``lat`` → spaCy ``la_core_web_sm`` (LatinCy), with Stanza ``la`` as
  fallback. LatinCy scores 88.1% on UD lat-PROIEL dev (Stanza:
  84.9%), again ~5× faster.

Both LatinCy models are HuggingFace-hosted spaCy wheels. Install every
model from ``lemma-models.txt`` rather than by hand::

    make install-lemma-models          # both halves, in the right order
    # or: uv pip install -e '.[lemma]' && uv pip install -r lemma-models.txt

Two halves because they are two kinds of dependency. The ``[lemma]`` extra
holds ordinary PyPI packages (``spacy``, ``stanza``, ``pyyaml``) resolved
through ``uv.lock``. The model wheels are pinned direct URLs held **out** of
the lock on purpose: a URL dependency in the graph makes ``uv sync --locked``
fetch from github.com and huggingface.co while merely *verifying* the lock,
on every CI job, and a 429 from either failed the PR (#282).

``lemma-models.txt`` pins each wheel with a ``#sha256=`` fragment, and the
LatinCy pair to a **commit SHA**, so the bytes are immutable and verified.
Installing from a hand-written ``resolve/main/...`` URL gets neither, and
``main`` does move: the ``la_core_web_sm-3.9.0`` and ``-3.9.4`` URLs this
docstring used to name have both since 404'd.
``tests/test_lemma_models_pinning.py`` enforces all of it.

See lemmatize-perf-plan memory for the full eval methodology + numbers.

Both backends are wrapped in this module so the importer doesn't
care which engine produced a token — it just consumes
:class:`Token`. Framework imports are deferred to ``__init__`` so
importing the module on a plain (no-``[lemma]``-extras) install
doesn't hard-fail; only constructing a :class:`Lemmatizer` actually
touches the heavy deps.
"""

from __future__ import annotations

import itertools
import pickle
import re
import sys
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any


class UnsupportedLanguageError(RuntimeError):
    """Raised when the lemmatizer can't service a given language code.

    Callers (the glossary importer) treat this as a signal to fall
    back to surface-form regex matching rather than an error to halt
    on.
    """


# How many Stanza Documents to pass to `bulk_process` at once. 256 is
# a sweet spot: big enough to amortize Stanza's per-call overhead (the
# 2.7× speedup over per-text calls measured on grc), small enough that
# the working set stays bounded for typical philosophical chunks
# (~500-2000 chars each). Tune if you see memory pressure or want
# more parallelism — Stanza's own intra-document batching is
# orthogonal and already at sane defaults.
_STANZA_BULK_SIZE = 256


class _NullSink:
    """Write-only file stand-in that discards everything.

    Lets the spawn probe below walk the whole pickle graph without
    materialising the serialized model — ``de_core_news_sm`` is ~80 MB
    resident and ``la_core_web_sm`` more, and we only care whether the
    walk raises.
    """

    def write(self, _b: object) -> None:
        return None


def _unpicklable_reason(*payloads: object) -> Exception | None:
    """Return the exception raised trying to pickle ``payloads``, or
    ``None`` when all of them pickle cleanly.

    Uses ``multiprocessing``'s own ``ForkingPickler`` rather than plain
    ``pickle`` so the verdict matches what ``Process.start()`` will do:
    the forking pickler registers extra reducers (connections, some
    locks) and therefore accepts payloads plain ``pickle`` rejects.
    """

    from multiprocessing.reduction import ForkingPickler

    for payload in payloads:
        try:
            ForkingPickler(_NullSink()).dump(payload)
        except (pickle.PicklingError, TypeError, AttributeError) as exc:
            return exc
    return None


def _spacy_extension_state() -> object | None:
    """spaCy's process-global ``Doc``/``Span``/``Token`` extension
    registry, or ``None`` if spaCy isn't importable.

    This is a payload ``Language._multiprocessing_pipe`` hands to each
    spawned worker, and — unlike the pipeline itself — it is **global to
    the process**, not owned by the model that filled it. Importing
    ``la_core_web_sm`` registers a lambda getter here, after which
    *every* model in the process is unpicklable, ``en_core_web_sm``
    included. So it has to be probed alongside the pipeline; probing
    the pipeline alone reports "picklable" and prevents nothing.
    """

    try:
        from spacy.tokens.underscore import Underscore
    except ImportError:  # pragma: no cover — spaCy is present wherever
        return None      # a spaCy backend was constructed
    return Underscore.get_state()


_WORD_RE = re.compile(r"\S+")


def _pipeline_text(text: str) -> str:
    """The form a model is fed, which is not the form the corpus stores.

    NFC, and it has to be. Handed the decomposed text ``chunks.text``
    holds for 16,032 chunks, ``grc_dep_web_sm``'s lookups miss and it
    falls back to something close to the surface: measured over 300 live
    non-NFC grc chunks, 2,313 of 51,549 lemmas changed, ``λέγων`` staying
    ``λέγων`` instead of resolving to ``λέγω`` and ``κατηγορίας·``
    carrying its ano teleia into the lemma.

    Normalizing here rather than in the caller (#311) is what lets the
    offsets stay indexed to the caller's string: composition shortens the
    text, and a chunk whose accents are combining marks moves every token
    after the first one of them. :class:`_SourceOffsets` already exists
    for the rewrite ``la_core_web_sm``'s tokenizer performs (#307), and
    an NFC difference is the same shape — it never merges or splits a
    whitespace-delimited word, so the word-by-word map holds. Measured
    over the whole non-NFC population (16,032 chunks, 853,894 words):
    zero unusable maps and zero words landing on the wrong span.
    """

    return unicodedata.normalize("NFC", text)


class _SourceOffsets:
    """Maps a span of the text a pipeline *tokenized* back onto the span
    of the text the caller *handed us* (#307, #311).

    ``spacy.Token.idx`` indexes ``doc.text``, which is only the caller's
    string while nothing between the two rewrote it. ``la_core_web_sm``
    does rewrite it — and in the tokenizer, not in a pipeline component:
    ``LatinTokenizer.__call__`` runs ``preprocess()`` over the raw string
    *before* ``Tokenizer.__call__`` ever sees it, applying
    ``separate_ligatures`` (``Æ``→``Ae``, +1 char), ``remove_macrons``,
    ``remove_accents`` (NFD, then drop every ``Mn`` — −1 char per
    combining mark), ``norm_v_j``, ``lowercase_line_initials`` and
    ``norm_spacing`` (**every whitespace run collapsed to one space, and
    the ends stripped**). The last of those alone puts every token after
    the chunk's first line break at the wrong offset.

    :func:`_pipeline_text`'s NFC is the second rewrite, and it applies to
    every language rather than to ``lat`` alone: composing an accent
    stored as a combining mark costs a character, so every token after
    the first one drifts (#311).

    So the offsets are recovered rather than computed. The load-bearing
    invariant is that none of those steps merges or splits a word:
    ``processed.split()`` and ``source.split()` stay index-aligned
    one-to-one, whatever happens to the whitespace between them or to
    the characters inside them. That makes the map a word-by-word
    correspondence, with a short character alignment inside each word
    (common prefix, common suffix, and whatever is left over
    interpolated between them) so that a token which is only *part* of a
    word — LatinCy's ``enclitic_splitter`` cuts ``uirumque`` into
    ``uirum`` + ``que`` — still lands on its own slice of the source.

    When the invariant does not hold, :attr:`usable` is false and every
    :meth:`span` refuses. Refusing costs a lemma row; guessing writes a
    plausible wrong offset, which is the defect this class exists to
    fix, so it is not a close call.

    Measured against ``data/index.sqlite`` on 2026-08-09: over 1,205 lat
    chunks (including the five longest in the corpus, up to 127,001
    chars) the live ``la_core_web_sm`` produced 127,539 non-punctuation
    tokens. Zero of their raw ``t.idx`` spans matched the source text;
    127,539 of 127,539 matched after this map, with no chunk failing the
    word-count invariant. The NFC case was measured the same way over
    the whole non-NFC population — 16,032 chunks, 853,894 words, zero
    unusable maps and zero words landing on the wrong span.
    """

    __slots__ = ("_cache", "_processed", "_pwords", "_source", "_swords", "usable")

    def __init__(self, processed: str, source: str) -> None:
        self._processed = processed
        self._source = source
        self._pwords = _word_spans(processed)
        self._swords = _word_spans(source)
        self.usable = len(self._pwords) == len(self._swords)
        self._cache: dict[int, list[int]] = {}

    def span(self, start: int, end: int) -> tuple[int, int] | None:
        """The ``(start, end)`` in the source text for a ``doc.text``
        span, or ``None`` when it cannot be placed."""

        if not self.usable:
            return None
        index = _word_index_at(self._pwords, start)
        if index is None:
            return None
        p_start, p_end = self._pwords[index]
        if end > p_end:
            # A token that straddles a word boundary would mean the
            # tokenizer joined across whitespace; nothing in `preprocess`
            # can produce that, so treat it as the invariant breaking.
            return None
        s_start, s_end = self._swords[index]
        offsets = self._cache.get(index)
        if offsets is None:
            offsets = _char_offsets(
                self._processed[p_start:p_end], self._source[s_start:s_end]
            )
            self._cache[index] = offsets
        return s_start + offsets[start - p_start], s_start + offsets[end - p_start]


def _word_spans(text: str) -> list[tuple[int, int]]:
    """``(start, end)`` of every whitespace-delimited run in ``text``."""

    return [(m.start(), m.end()) for m in _WORD_RE.finditer(text)]


def _word_index_at(words: list[tuple[int, int]], pos: int) -> int | None:
    """Index of the word span containing ``pos``, or ``None`` when
    ``pos`` falls in whitespace or past the end."""

    low, high = 0, len(words) - 1
    while low <= high:
        mid = (low + high) // 2
        start, end = words[mid]
        if pos < start:
            high = mid - 1
        elif pos >= end:
            low = mid + 1
        else:
            return mid
    return None


def _char_offsets(processed: str, source: str) -> list[int]:
    """``map[i]`` = offset into ``source`` for ``processed[i]``, with an
    end sentinel at ``map[len(processed)]``.

    Equal lengths — the overwhelming majority, since ``v``→``u``,
    ``j``→``i``, macron removal and case folding are all one-for-one —
    map through unchanged. Otherwise the shared prefix and shared suffix
    pin both ends and the differing middle is interpolated: the middle is
    at most a couple of characters (a ligature expanding, a combining
    mark dropping), and the whole point of pinning the suffix is that
    everything after it is exact regardless.
    """

    if len(processed) == len(source):
        return list(range(len(source) + 1))
    head = 0
    while head < len(processed) and head < len(source) and processed[head] == source[head]:
        head += 1
    tail = 0
    while (
        tail < len(processed) - head
        and tail < len(source) - head
        and processed[-1 - tail] == source[-1 - tail]
    ):
        tail += 1
    offsets = list(range(head))
    p_middle = len(processed) - head - tail
    s_middle = len(source) - head - tail
    for i in range(p_middle):
        offsets.append(head + min(s_middle, (i * s_middle) // p_middle))
    offsets.extend(range(len(source) - tail, len(source) + 1))
    return offsets


_LEMMA_ALLOWED_PUNCT = frozenset(
    (
        "-",   # mid-word hyphen — "black-box", "Sturm-und-Drang"
        "'",   # ASCII apostrophe — "O'Connor", elided forms
        "ʼ",   # MODIFIER LETTER APOSTROPHE (U+02BC) — Stanza Greek crasis
        "'",  # RIGHT SINGLE QUOTATION MARK (U+2019) — typeset apostrophe
        "·",   # MIDDLE DOT (U+00B7) — Greek "ano teleia" appears in some lemmas
    )
)


def is_valid_lemma(lemma: str) -> bool:
    """Reject lemmas that aren't real words.

    spaCy and Stanza both emit tokens for punctuation, numbers, and
    line-break artifacts from scanned/OCR'd source text. Those clutter
    the concordance — the user clicks ``All German`` sorted A→Z and
    sees ``$``, ``--`` (1,497 occurrences as PROPN), ``+20``,
    ``A.smith``, ``A=25``. None of these belong in a lemma index of a
    philosophical corpus.

    The rule: a valid lemma's first character is a Unicode Letter, and
    every other character is either a Letter, a Mark (combining
    diacritic), or one of a small whitelist of mid-word punctuation
    (hyphen + apostrophe variants). This:

    * Drops ``-``-prefixed line-break fragments (`-begriff`, `-instinkt`)
    * Drops punctuation-only tokens (``--``, ``$``, ``(=``, ``-^``)
    * Drops numeric-only tokens (``+20``, ``-3``)
    * Drops English contraction tails spaCy emits as standalone (``'s``)
    * Drops scan/OCR junk that starts with a letter but contains
      symbols or digits (``A.smith``, ``A=25``, ``A11``, ``A.``)
    * Preserves single-letter words (Greek ὁ / ἡ / ᾧ, Latin a / e)
    * Preserves Umlaut-leading German nouns (Über, Äußerung)
    * Preserves hyphenated compounds and possessives
      (``black-box``, ``O'Connor``)
    * Preserves any non-Latin script's words

    Linguistic-mention edge cases (Hegel discussing the German suffix
    ``-keit`` as a standalone term) are collateral damage — rarer than
    the genuine noise and outside the concordance's primary use case.

    Empty string also fails — defensive.
    """

    if not lemma:
        return False
    if not unicodedata.category(lemma[0]).startswith("L"):
        return False
    for ch in lemma:
        cat = unicodedata.category(ch)
        if cat.startswith(("L", "M")):
            continue
        if ch in _LEMMA_ALLOWED_PUNCT:
            continue
        return False
    return True


#: Greek script, both the core block and the Extended/polytonic block —
#: the same range `agent/language.py`'s query-language detector uses.
_GREEK_LETTER_RE = re.compile(r"[Ͱ-Ͽἀ-῿]")
#: ASCII Latin letters. Deliberately not "any Latin-alphabet language" —
#: #430 measured the actual embedded content as Latin prose (Diels-Kranz
#: testimonia, the medieval Latin translation of *Oeconomica* III), not
#: French or German wearing the same alphabet, so this only ever routes
#: to the `lat` model.
_LATIN_LETTER_RE = re.compile(r"[A-Za-z]")
_WORD_RE = re.compile(r"\S+")


def _word_script(word: str) -> str | None:
    """'greek' if `word` contains a Greek letter, 'latin' if it contains
    an ASCII Latin one (and no Greek), else None — a bare number or
    punctuation run, inconclusive on its own and left to whichever
    neighboring classification it sits inside."""

    if _GREEK_LETTER_RE.search(word):
        return "greek"
    if _LATIN_LETTER_RE.search(word):
        return "latin"
    return None


def find_alt_script_runs(text: str, own_lang: str) -> list[tuple[str, int, int]]:
    """Character spans in `text` whose script doesn't match `own_lang`,
    each tagged with the lemmatizer language that should handle it (#430).

    For a `grc` chunk, the alternate is ASCII-Latin runs, tagged `lat` —
    embedded Latin prose lemmatized under the Greek model was entering
    `lemma_counts` as though it were Greek vocabulary. For any other
    chunk, the alternate is Greek-script runs, tagged `grc` — a Greek
    quotation inside an English, French, German or Latin edition.

    A run is a maximal sequence of consecutive alt-script words (`\\S+`
    tokens); a neutral word (digits, bare punctuation) between two
    alt-script words does not break the run, since it carries no script
    of its own and reads as part of the same embedded passage — the
    line-number debris in a Latin apparatus note is the case this
    matters for. A neutral word is not, on its own, enough to *start* or
    *extend* a run past the last actual alt-script word, so trailing
    neutral tokens are excluded — `runs[i][2]` (the end offset) is
    always the end of an alt-script word, never of the neutral token
    after it.
    """

    alt_target = "latin" if own_lang == "grc" else "greek"
    alt_lang = "lat" if own_lang == "grc" else "grc"

    runs: list[tuple[str, int, int]] = []
    run_start: int | None = None
    run_end: int | None = None

    for m in _WORD_RE.finditer(text):
        script = _word_script(m.group())
        if script == alt_target:
            if run_start is None:
                run_start = m.start()
            run_end = m.end()
        elif script is not None and run_start is not None:
            # A confirmed word of the OTHER script — not a neutral
            # digit/punctuation run — closes the run.
            runs.append((alt_lang, run_start, run_end))
            run_start = run_end = None
        # script is None (neutral): no-op. The run, if open, stays open
        # at its last confirmed end; a later alt-script word extends it
        # across the gap, and a later own-script word still closes it
        # without ever having grown to include the neutral token.
    if run_start is not None:
        runs.append((alt_lang, run_start, run_end))
    return runs


def mask_runs(text: str, runs: list[tuple[str, int, int]]) -> str:
    """`text` with each run's span blanked to spaces, character offsets
    preserved, so the primary lemmatizer's tokenizer never sees content
    that belongs to the alternate-language pass.

    Existing whitespace inside a run stays whitespace rather than being
    touched twice — irrelevant to the output (a space stays a space
    either way) but keeps this idempotent if ever called twice on
    overlapping runs.
    """

    if not runs:
        return text
    chars = list(text)
    for _, start, end in runs:
        for i in range(start, end):
            if not chars[i].isspace():
                chars[i] = " "
    return "".join(chars)


#: Greek letters visually confusable with an ASCII Latin letter in a
#: broken-serif OCR scan (#446). The 13 capitals are the standard
#: Greek/Latin confusable set (Α/A, Β/B, Ε/E, Ζ/Z, Η/H, Ι/I, Κ/K, Μ/M,
#: Ν/N, Ο/O, Τ/T, Υ/Y, Χ/X). `l`/`o` are added because sampling #446's
#: 251-row residue showed those two lowercase letters land, every time,
#: on the head of a capitalized proper name (Ισραήλ, Ιωσήφ, Οζειήλ) —
#: a broken capital Ι or Ο read as lowercase Latin rather than as the
#: correct uppercase Greek letter. The other nine lowercase letters
#: found as glued prefixes (a, b, c, d, e, g, m, n, s, v) did NOT
#: support a confident 1:1 mapping on inspection — some prefix ordinary
#: words, not names, and Greek's lowercase forms don't visually
#: resemble most of them — so they are deliberately left unmapped.
_GRC_ASCII_CONFUSABLES: dict[str, str] = {
    "A": "Α", "B": "Β", "E": "Ε", "H": "Η", "I": "Ι", "K": "Κ",
    "M": "Μ", "N": "Ν", "O": "Ο", "T": "Τ", "X": "Χ", "Y": "Υ", "Z": "Ζ",
    "l": "Ι", "o": "Ο",
}  # fmt: skip
#: A `\S+` word's "real" start — whitespace, start-of-string, or one of
#: the apostrophe-shaped marks the Septuagint uses with no space before
#: a Hebrew name starting with a guttural (ʾAleph/ʿAyin), and that also
#: opens direct speech: "’Aχεικὰμ" (Achim), "‘Yμεῖς", "'Aλλʼ". Written
#: as a negative lookbehind on the complement so start-of-string works
#: for free (nothing there to violate the assertion).
_WORD_START_RE = r"(?<![^\s'ʼ’‘])"
_ASCII_CONFUSABLE_PREFIX_RE = re.compile(
    _WORD_START_RE + "([" + "".join(_GRC_ASCII_CONFUSABLES) + r"])(?=[Ͱ-Ͽἀ-῿])"
)
#: A run of Roman-numeral characters glued directly onto a Greek word
#: with no separating space — a Septuagint chapter/verse marker, mostly,
#: occasionally a book/act marker in Aristotle or Euripides. Two or more
#: characters is unambiguous citation debris regardless of which letters
#: they are; a bare single V, C or L is also unambiguous, since none of
#: the three has a Greek homoglyph. A bare single I or X is claimed by
#: `_GRC_ASCII_CONFUSABLES` above instead — #446's sample showed those
#: are always a name's initial letter, never a citation on their own.
_GLUED_NUMERAL_RE = re.compile(_WORD_START_RE + r"((?:[IVXLC]{2,})|[VCL])(?=[Ͱ-Ͽἀ-῿])")


def fix_grc_ascii_prefix_confusables(text: str) -> str:
    """`text` with a leading ASCII run glued onto a Greek word repaired
    (#446). `find_alt_script_runs` never sees these: the word contains a
    Greek letter, so it classifies as `'greek'` (own script) and is fed
    to the primary model whole, prefix and all.

    A glued numeral run is blanked to spaces — citation debris, not
    vocabulary. A single Latin/Greek-confusable letter is remapped to
    its Greek codepoint in place, since it is almost always the Greek
    word's own initial letter, misencoded — stripping it (as a naive
    "any leading ASCII" rule would) truncates a proper name instead of
    recovering it. Both substitutions are character-for-character, so
    offsets into `text` stay valid without remapping.

    The numeral pass runs first: it only ever matches characters absent
    from the confusables map (a 2+-run of `[IVXLC]`, or a bare V/C/L),
    so the two passes never compete for the same character.
    """

    text = _GLUED_NUMERAL_RE.sub(lambda m: " " * len(m.group(1)), text)
    return _ASCII_CONFUSABLE_PREFIX_RE.sub(
        lambda m: _GRC_ASCII_CONFUSABLES[m.group(1)], text
    )


def fix_grc_lemma_ascii_prefix(surface: str, lemma: str) -> str:
    """#456: the mirror direction of #446, baked into `grc_dep_web_sm`'s
    own lemma dictionary instead of a corpus text. A clean, all-Greek
    `surface` can still come back from the model with an ASCII-confusable
    leading character in its `lemma` (`νησαίων` → `Nησαῖος`) — #446's
    :func:`fix_grc_ascii_prefix_confusables` runs on the *input* text and
    cannot touch this, since there is no ASCII anywhere in the surface
    form for it to find.

    Only fires when `surface` is entirely non-ASCII: an ASCII-bearing
    surface form is #446's own territory (the confusable is in the input,
    not manufactured by the model), so leaving it alone here keeps the
    two fixes from double-guessing the same row.
    """

    if not lemma or lemma[0] not in _GRC_ASCII_CONFUSABLES:
        return lemma
    if any(ch.isascii() and ch.isalpha() for ch in surface):
        return lemma
    return _GRC_ASCII_CONFUSABLES[lemma[0]] + lemma[1:]


@dataclass(frozen=True)
class Token:
    """One token of a lemmatised chunk.

    ``surface``, ``start``, ``end`` index into the original chunk
    text exactly as it was passed to :meth:`Lemmatizer.tokens`.
    ``lemma`` is NFC-normalised so equality comparisons against
    ``terms.lemma`` (also NFC at write time) are exact.

    ``pos`` is the Universal Dependencies coarse part-of-speech
    (NOUN, VERB, ADJ, …), and ``feats`` is the UD morph-features
    string (e.g. ``"Case=Acc|Gender=Fem|Number=Sing"``). Both are
    optional because not every backend tags every token, and
    pre-backfill rows in ``chunk_lemmas`` carry NULL for these fields.
    """

    surface: str
    start: int
    end: int
    lemma: str
    pos: str | None = None
    feats: str | None = None


class Lemmatizer:
    """Lemmatizer for one language. Constructed once and reused — the
    underlying spaCy model loads its weights at ``__init__`` time and
    keeps them resident for the lifetime of the instance."""

    def __init__(self, lang: str) -> None:
        self.lang = lang
        self._backend: str | None = None
        self._nlp: Any | None = None
        if lang == "deu":
            self._init_spacy_de()
        elif lang == "fra":
            self._init_spacy_fr()
        elif lang == "eng":
            self._init_spacy_en()
        elif lang == "grc":
            # Prefer LatinCy spaCy model (faster + higher lemma
            # accuracy on UD-PROIEL gold); fall back to Stanza if the
            # spaCy model isn't installed so existing setups don't
            # break.
            if not self._try_init_spacy_grc():
                self._init_stanza_grc()
        elif lang == "lat":
            if not self._try_init_spacy_lat():
                self._init_stanza_lat()
        elif lang in ("heb", "ara"):
            self._init_stanza_generic(lang)
        else:
            raise UnsupportedLanguageError(
                f"no lemmatizer registered for language {lang!r}"
            )

    @property
    def backend(self) -> str:
        """``spacy`` or ``stanza`` — which engine backs this instance."""

        return self._backend or "unknown"

    @property
    def model(self) -> str:
        """Installed spaCy model name, or ISO 639-3 code for Stanza.

        Qualified with the model's language, because spaCy's ``meta``
        splits the two: ``la_core_web_sm`` and ``en_core_web_sm`` both
        report ``name='core_web_sm'``, which made the two indis-
        tinguishable in a log line — including the spawn-fallback notice
        below, where knowing *which* model refused to pickle is the
        whole point.
        """

        if self._backend == "spacy" and self._nlp is not None:
            lang = str(self._nlp.meta.get("lang", "")).strip()
            name = str(self._nlp.meta.get("name", "?"))
            return f"{lang}_{name}" if lang else name
        if self._backend == "stanza":
            return self.lang
        return "?"

    def _init_spacy_de(self) -> None:
        try:
            import spacy
        except ImportError as exc:
            raise UnsupportedLanguageError(
                "spaCy not installed; install the lemma extras: "
                "uv pip install -e '.[lemma]'"
            ) from exc
        try:
            # Drop `parser` and `ner` — downstream consumers only read
            # tagger/morphologizer/lemmatizer output, so leaving the
            # parse tree and entity recognition enabled was pure
            # overhead (~2-3× per-chunk cost). See lemmatize-perf-plan
            # memory for the full optimization ranking.
            self._nlp = spacy.load(
                "de_core_news_sm", disable=["parser", "ner"]
            )
        except OSError as exc:
            raise UnsupportedLanguageError(
                "spaCy model `de_core_news_sm` not installed; "
                "install the model wheels: `make install-lemma-models` "
                "(they are not in the `[lemma]` extra — see #282)"
            ) from exc
        self._backend = "spacy"

    def _init_spacy_fr(self) -> None:
        try:
            import spacy
        except ImportError as exc:
            raise UnsupportedLanguageError(
                "spaCy not installed; install the lemma extras: "
                "uv pip install -e '.[lemma]'"
            ) from exc
        try:
            self._nlp = spacy.load(
                "fr_core_news_sm", disable=["parser", "ner"]
            )
        except OSError as exc:
            raise UnsupportedLanguageError(
                "spaCy model `fr_core_news_sm` not installed; "
                "install the model wheels: `make install-lemma-models` "
                "(they are not in the `[lemma]` extra — see #282)"
            ) from exc
        self._backend = "spacy"

    def _init_spacy_en(self) -> None:
        """spaCy ``en_core_web_sm`` lemmatizer. Standard English UD
        pipeline; ~98% accuracy on EWT gold. Same shape as the deu
        / fra init paths — disable ``parser`` and ``ner`` since we
        only consume the tagger + lemmatizer output.

        The model isn't on PyPI by name; it installs from the pinned,
        hash-verified URL in ``lemma-models.txt`` via
        ``make install-lemma-models``. Don't hand-write the URL — the
        ``#sha256=`` fragment is the only integrity check left now that
        these wheels are deliberately outside ``uv.lock`` (#282).
        """

        try:
            import spacy
        except ImportError as exc:
            raise UnsupportedLanguageError(
                "spaCy not installed; install the lemma extras: "
                "uv pip install -e '.[lemma]'"
            ) from exc
        try:
            self._nlp = spacy.load(
                "en_core_web_sm", disable=["parser", "ner"]
            )
        except OSError as exc:
            raise UnsupportedLanguageError(
                "spaCy model `en_core_web_sm` not installed; "
                "install the model wheels: `make install-lemma-models` "
                "(pinned in `lemma-models.txt`, not the `[lemma]` extra)"
            ) from exc
        self._backend = "spacy"

    def _init_stanza_generic(self, lang: str) -> None:
        """Stanza pipeline for languages without a spaCy model in our
        install set — currently Hebrew (``heb``) and Arabic (``ara``).
        Same shape as ``_init_stanza_grc`` but maps ISO 639-3 →
        Stanza's two-letter codes (``he`` / ``ar``)."""

        try:
            import stanza
        except ImportError as exc:
            raise UnsupportedLanguageError(
                "Stanza not installed; install the lemma extras: "
                "uv pip install -e '.[lemma]'"
            ) from exc
        # ISO 639-3 → Stanza's two-letter codes. Add more entries here
        # when extending to other Stanza-only languages.
        stanza_lang = {"heb": "he", "ara": "ar"}.get(lang)
        if stanza_lang is None:
            raise UnsupportedLanguageError(
                f"_init_stanza_generic: no Stanza code mapping for {lang!r}"
            )
        try:
            self._nlp = stanza.Pipeline(
                lang=stanza_lang,
                processors="tokenize,pos,lemma",
                download_method="reuse_resources",
                verbose=False,
            )
        except FileNotFoundError:
            stanza.download(stanza_lang, verbose=False)
            self._nlp = stanza.Pipeline(
                lang=stanza_lang,
                processors="tokenize,pos,lemma",
                download_method="reuse_resources",
                verbose=False,
            )
        self._backend = "stanza"

    def _try_init_spacy_grc(self) -> bool:
        """Try to load LatinCy's grc_dep_web_sm. Returns True on
        success; False (with the spaCy backend NOT set) when the
        model wheel isn't installed — caller then falls back to
        Stanza so old setups still work."""

        try:
            import spacy
        except ImportError:
            return False
        try:
            # Disable `parser` (we don't use the dep tree) and
            # `senter` (we never split by sentence — chunks are the
            # unit). Keep tagger/morphologizer/lemmatizer.
            self._nlp = spacy.load(
                "grc_dep_web_sm", disable=["parser", "senter"]
            )
        except OSError:
            return False
        self._backend = "spacy"
        return True

    def _try_init_spacy_lat(self) -> bool:
        """Try to load LatinCy's la_core_web_sm. Same fallback shape
        as ``_try_init_spacy_grc``."""

        try:
            import spacy
        except ImportError:
            return False
        try:
            # The LatinCy lat pipeline includes
            # ``normer, harmonizer, uv_normalizer, remorpher`` — kept
            # on; they're tuned by the model author and improve lemma
            # quality on the Latin orthographic conventions our corpus
            # uses (u/v, j/i, classical/medieval spellings). Only
            # disable the parser (unused) and ner (we don't index
            # entities).
            #
            # Those four components are NOT what rewrites the text under
            # the surface offsets (#307 guessed they were). `normer`
            # assigns ``token.norm_`` and leaves ``token.text`` alone;
            # the rewriting is in ``LatinTokenizer.preprocess()``, which
            # runs before tokenization and cannot be disabled from here
            # at all. Turning these off would forfeit the lemma quality
            # and fix nothing — `_SourceOffsets` is what fixes it.
            self._nlp = spacy.load(
                "la_core_web_sm", disable=["parser", "ner"]
            )
        except OSError:
            return False
        self._backend = "spacy"
        return True

    def _init_stanza_grc(self) -> None:
        try:
            import stanza
        except ImportError as exc:
            raise UnsupportedLanguageError(
                "Stanza not installed; install the lemma extras: "
                "uv pip install -e '.[lemma]'"
            ) from exc
        # First-run: stanza.download fetches the model into
        # `stanza.resources.common.DEFAULT_MODEL_DIR` — scoped by the stanza
        # release, so a version bump re-pays this (#530), and not
        # ~/stanza_resources/. The download_method=DownloadMethod
        # .REUSE_RESOURCES (default since 1.5) skips when present, so
        # this is a one-time cost we pay implicitly.
        try:
            self._nlp = stanza.Pipeline(
                lang="grc",
                processors="tokenize,pos,lemma",
                # Stanza's Pipeline blocks the first run on a model
                # download. download_method=None forces an explicit
                # download() up-front; we do that in a guarded try so
                # the user gets a clean error rather than a half-
                # initialised pipeline.
                download_method="reuse_resources",
                verbose=False,
            )
        except FileNotFoundError:
            stanza.download("grc", verbose=False)
            self._nlp = stanza.Pipeline(
                lang="grc",
                processors="tokenize,pos,lemma",
                download_method="reuse_resources",
                verbose=False,
            )
        self._backend = "stanza"

    def _init_stanza_lat(self) -> None:
        try:
            import stanza
        except ImportError as exc:
            raise UnsupportedLanguageError(
                "Stanza not installed; install the lemma extras: "
                "uv pip install -e '.[lemma]'"
            ) from exc
        try:
            self._nlp = stanza.Pipeline(
                lang="la",
                processors="tokenize,pos,lemma",
                download_method="reuse_resources",
                verbose=False,
            )
        except FileNotFoundError:
            stanza.download("la", verbose=False)
            self._nlp = stanza.Pipeline(
                lang="la",
                processors="tokenize,pos,lemma",
                download_method="reuse_resources",
                verbose=False,
            )
        self._backend = "stanza"

    def tokens(self, text: str) -> Iterable[Token]:
        """Yield one :class:`Token` per word in ``text``. Whitespace
        and punctuation tokens are skipped — the importer only cares
        about content words that can plausibly carry a lemma match."""

        if self._backend == "spacy":
            yield from self._tokens_spacy(text)
        elif self._backend == "stanza":
            yield from self._tokens_stanza(text)
        else:  # pragma: no cover — guarded by __init__
            raise UnsupportedLanguageError(self.lang)

    def batch_pipe(
        self,
        items: Iterable[tuple[str, object]],
        *,
        batch_size: int = 64,
        n_process: int = 1,
    ) -> Iterable[tuple[list[Token], object]]:
        """Stream-process ``(text, context)`` pairs and yield
        ``(tokens, context)`` pairs in input order.

        For the spaCy backends (deu, fra) this delegates to
        ``nlp.pipe(..., as_tuples=True, batch_size=N, n_process=N)``,
        which is dramatically faster than per-text ``nlp(text)``
        calls — pipeline state is reused across texts and ``n_process
        > 1`` splits the work across worker processes, each holding
        its own model copy (~80 MB for de_core_news_sm).

        For Stanza backends batching offers fewer wins via this API,
        so we fall back to per-text calls. (Future work: switch grc
        to spaCy if accuracy is acceptable — see the
        lemmatize-perf-plan memory.)

        ``n_process > 1`` is downgraded to 1 when the payload spaCy
        would hand its workers cannot be pickled — see
        :meth:`_safe_n_process` and #262.
        """

        if self._backend == "spacy":
            n_process = self._safe_n_process(n_process)
            for doc, (context, source) in self._nlp.pipe(
                self._prepared(items),
                batch_size=batch_size,
                n_process=n_process,
                as_tuples=True,
            ):
                yield list(self._tokens_from_spacy_doc(doc, source)), context
        elif self._backend == "stanza":
            yield from self._batch_pipe_stanza(items)
        else:  # pragma: no cover — guarded by __init__
            raise UnsupportedLanguageError(self.lang)

    def _batch_pipe_stanza(
        self, items: Iterable[tuple[str, object]]
    ) -> Iterable[tuple[list[Token], object]]:
        # Stanza's `Pipeline.bulk_process` accepts a list of
        # Documents and processes them in one go, amortizing the
        # per-call overhead that dominates per-chunk usage.
        # Measured 2.7× on grc against per-text `nlp(text)` calls
        # (see lemmatize-perf-plan memory). The intra-batch
        # tokenize/pos/lemma batch sizes are already tuned by
        # Stanza defaults — raising them further had no effect.
        import stanza

        items_iter = iter(self._prepared(items))
        while True:
            batch = []
            contexts = []
            for text, ctx in itertools.islice(items_iter, _STANZA_BULK_SIZE):
                batch.append(stanza.Document([], text=text))
                contexts.append(ctx)
            if not batch:
                break
            for doc, (ctx, source) in zip(
                self._nlp.bulk_process(batch), contexts, strict=True
            ):
                yield list(self._tokens_from_stanza_doc(doc, source)), ctx

    def _safe_n_process(self, n_process: int) -> int:
        """``n_process``, downgraded to 1 when spaCy's spawn payload
        would fail to pickle (#262).

        Checked BEFORE the pipe rather than recovered from afterwards,
        because there is nothing to recover to.
        ``Language._multiprocessing_pipe`` primes its worker queues
        (``sender.send()`` twice — up to ``2 × n_process × batch_size``
        texts) *before* ``for proc in procs: proc.start()``, and its
        cleanup ``try/finally`` starts only after that loop. A spawn that
        raises therefore leaks the ``mp.Queue`` objects with their
        feeder threads still holding megabytes destined for a child that
        was never created. ``multiprocessing.util._exit_function`` joins
        those threads at interpreter shutdown, and they block forever in
        ``os_write`` on a pipe nobody drains: the operator sees a command
        that "finished" and never exits (18m47s of wall clock for 1.62s
        of CPU on #262's run, ended by ``kill -9``). Catching the
        ``PicklingError`` does not help — verified: a script that caught
        it, printed, and fell off the end still had to be killed.

        Cost when the payload IS picklable: one throwaway serialization
        of the pipeline (~0.03-0.4 s for the ``_sm`` models we ship,
        against a pass measured in minutes), paid once per run and only
        when parallelism was actually requested.
        """

        if n_process == 1:
            return 1
        reason = _unpicklable_reason(self._nlp, _spacy_extension_state())
        if reason is None:
            return n_process
        print(
            f"lemmatize: {self.model} cannot be handed to spaCy's spawn "
            f"workers ({type(reason).__name__}: {reason}); "
            f"running with n_process=1 instead of {n_process}.",
            file=sys.stderr,
        )
        return 1

    def _prepared(
        self, items: Iterable[tuple[str, object]]
    ) -> Iterable[tuple[str, tuple[object, str]]]:
        """``(pipeline text, (caller context, source text))`` per item.

        The caller's string rides along so the token builders can map
        offsets back onto it. ``nlp.pipe`` zips contexts back on in THIS
        process — spaCy tees the stream and only the text half crosses to
        a worker — so carrying it costs no extra pickling even at
        ``n_process > 1``.
        """

        for text, context in items:
            yield _pipeline_text(text), (context, text)

    def _tokens_spacy(self, text: str) -> Iterable[Token]:
        yield from self._tokens_from_spacy_doc(self._nlp(_pipeline_text(text)), text)

    def _tokens_from_spacy_doc(self, doc, source: str) -> Iterable[Token]:
        """Tokens whose ``start``/``end`` index ``source`` — the string
        the caller passed in — not ``doc.text`` (#307).

        The two are equal whenever nothing rewrote the text, which is the
        fast path: an equality test on the whole string, then plain
        ``t.idx`` arithmetic as before. Two things rewrite it. On
        essentially every ``lat`` chunk it is ``la_core_web_sm``'s
        tokenizer, which preprocesses its input before tokenizing (#307).
        On any language it is :func:`_pipeline_text`'s NFC, which differs
        from the stored text for 16,032 chunks — 16,010 of them ``grc``
        — and shortens it wherever an accent is stored as a combining
        mark (#311). Both are handled by :class:`_SourceOffsets`; the
        docstring here used to name only the first and call the other
        four languages the fast path unconditionally.

        ``surface`` follows the offsets. It is the slice of the corpus
        text, so ``chunk_lemmas`` stores what the edition prints
        (``Jacob``, ``Ægypto``) rather than the pipeline's
        classicised respelling (``Iacob``, ``Aegypto``), and
        ``text[surface_start:surface_end] == surface_form`` holds as an
        invariant a consumer can rely on. The *lemma* is untouched: it
        still comes from the pipeline, where the normalization earns its
        keep.
        """

        offsets = None if doc.text == source else _SourceOffsets(doc.text, source)
        for t in doc:
            if t.is_space or t.is_punct:
                continue
            span = _source_span(offsets, t.idx, t.idx + len(t.text))
            if span is None:
                # Nothing sound to write. A row here would carry an
                # offset into a string that is not the one the
                # Reader renders — which is the bug, not a fallback.
                continue
            start, end = span
            surface = t.text if offsets is None else source[start:end]
            # spaCy returns morph as a special MorphAnalysis object
            # whose str() round-trips to the UD `Key=Val|...` shape
            # Stanza emits natively. None when empty.
            morph_str = str(t.morph) if str(t.morph) else None
            yield Token(
                surface=surface,
                start=start,
                end=end,
                lemma=self._spacy_lemma(t, surface),
                pos=t.pos_ or None,
                feats=morph_str,
            )

    def _spacy_lemma(self, t, surface: str) -> str:
        # NFC-normalise so equality with `terms.lemma` (also NFC
        # at write time) is exact. Do NOT lowercase — German
        # capitalises nouns and the lemmatizer's case carries
        # that signal (`Geist` vs `geist`).
        lemma = unicodedata.normalize("NFC", t.lemma_ or t.text)
        # getattr, not self.lang: several tests construct a
        # Lemmatizer via __new__ to skip the model-loading __init__,
        # which never sets .lang — treat that as "not grc" rather
        # than raise, since production always goes through __init__.
        if getattr(self, "lang", None) == "grc":
            lemma = fix_grc_lemma_ascii_prefix(surface, lemma)
        return lemma

    def _tokens_stanza(self, text: str) -> Iterable[Token]:
        yield from self._tokens_from_stanza_doc(self._nlp(_pipeline_text(text)), text)

    def _tokens_from_stanza_doc(self, doc, source: str) -> Iterable[Token]:
        """Tokens whose ``start``/``end`` index ``source`` — the caller's
        string — rather than the NFC form the pipeline was fed (#311).

        The two are equal for every heb/ara chunk in the corpus today, so
        this path takes the same whole-string-equality fast path the
        spaCy one does. It is written anyway because the alternative is
        to feed these models decomposed text, which is measurably worse
        (see :func:`_pipeline_text`), and normalizing without mapping is
        the defect itself.
        """

        offsets = None if doc.text == source else _SourceOffsets(doc.text, source)
        for sent in doc.sentences:
            for w in sent.words:
                # Stanza emits a punctuation upos for `.` `,` `;` etc.
                # and a synthetic SYM upos for non-alphabetic markers.
                if w.upos in {"PUNCT", "SYM"}:
                    continue
                token = _stanza_token(w, source, offsets)
                if token is not None:
                    yield token


def _source_span(
    offsets: _SourceOffsets | None, start: int, end: int
) -> tuple[int, int] | None:
    """A ``doc.text`` span in the caller's string, or ``None`` when it
    cannot be placed. No ``offsets`` means the two strings are the same."""

    return (start, end) if offsets is None else offsets.span(start, end)


def _stanza_token(w, source: str, offsets: _SourceOffsets | None) -> Token | None:
    """The :class:`Token` for one Stanza word, or ``None`` when it has no
    place in ``source``."""

    # Greek lemmas are conventionally lowercase, but
    # Stanza preserves the case of the surface — use the
    # lemma as-is after NFC.
    lemma = unicodedata.normalize("NFC", w.lemma or w.text)
    # `w.feats` is the UD-formatted morph string when
    # Stanza tagged any features; an empty string or
    # `_` when there's nothing to report. Coerce both
    # to None so the column is honest about gaps.
    feats = w.feats if w.feats and w.feats != "_" else None
    start, end, inherited = _stanza_char_span(w)
    # If even the parent has no span (rare — Stanza
    # sometimes emits synthetic tokens for empty heads),
    # skip rather than violate the NOT NULL constraint.
    if start is None or end is None or end <= start:
        return None
    span = _source_span(offsets, start, end)
    if span is None:
        # An offset into a string no consumer holds is
        # the bug, not a fallback — see #307.
        return None
    start, end = span
    # Only a word with a span of its own gets its surface from
    # the source. An expanded sub-word borrowed its parent's,
    # and slicing that would hand every clitic the whole parent
    # word.
    #
    # This is keyed on having a span, NOT on whether the text
    # needed mapping — the two are independent, and conflating
    # them was #314. The assignment used to live inside the
    # mapping branch, so it ran only when `doc.text != source`;
    # for `ara` the two are always equal, so `surface` stayed
    # `w.text` — the token text the *pipeline* produced. Stanza's
    # Arabic tokenizer rewrites that (hamza and alif variants
    # folded, shadda dropped), leaving 214 rows in 210 chunks
    # storing a string that is neither the corpus slice nor a
    # sub-word of it: `حرُم` against a span reading `حُرُمٌ`.
    surface = w.text if inherited else source[start:end]
    return Token(
        surface=surface,
        start=start,
        end=end,
        lemma=lemma,
        pos=w.upos or None,
        feats=feats,
    )


def _stanza_char_span(w) -> tuple[int | None, int | None, bool]:
    """``(start, end, inherited)``: a word's span in ``doc.text``, and
    whether it is its parent token's rather than its own."""

    # Multi-Word Token handling (Arabic clitic expansion,
    # German contraction splits, etc.): when Stanza splits
    # an input token like ``والكتاب`` into multiple words,
    # the expanded ``w.start_char`` / ``w.end_char`` are
    # None because there's no clean character span for the
    # sub-word in the original text. Fall back to the
    # parent token's span — every clitic in the same input
    # token shares it, which means multiple ``chunk_lemmas``
    # rows can have the same (surface_start, surface_end),
    # but token_index disambiguates them at PK level.
    if w.start_char is not None and w.end_char is not None:
        return w.start_char, w.end_char, False
    parent = getattr(w, "parent", None)
    if parent is None:
        return w.start_char, w.end_char, True
    return parent.start_char, parent.end_char, True


# Languages we know how to lemmatize. Importers check this before
# attempting `Lemmatizer(lang)` so they can pick the surface-form
# fallback eagerly instead of catching exceptions per call site.
SUPPORTED_LANGUAGES: frozenset[str] = frozenset(
    {
        "deu",  # spaCy de_core_news_sm
        "fra",  # spaCy fr_core_news_sm
        "eng",  # spaCy en_core_web_sm (added 2026-05-29)
        "grc",  # LatinCy grc_dep_web_sm → Stanza fallback
        "lat",  # LatinCy la_core_web_sm → Stanza fallback
        "heb",  # Stanza (he); model downloads on first run
        "ara",  # Stanza (ar); model downloads on first run
    }
)


def is_supported(lang: str) -> bool:
    """``True`` if :class:`Lemmatizer` can be constructed for ``lang``
    without raising. Cheap — does no model loading."""

    return lang in SUPPORTED_LANGUAGES
