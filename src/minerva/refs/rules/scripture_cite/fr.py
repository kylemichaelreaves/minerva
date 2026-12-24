"""French Sacy scripture cite rules."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import ClassVar

from .. import Candidate, ChunkInfo
from ._base import BaseScriptureCiteRule
from .de import ScriptureCiteRuleDe, ScriptureCiteRuleDeRoman
from .en import ScriptureCiteRuleEn, ScriptureCiteRuleEnRoman

_LEXICON_FR: dict[tuple[str | None, str], str] = {
    # Pentateuch — French abbrevs
    (None, "Gn"): "Genesis",
    (None, "Gen"): "Genesis",
    (None, "Ex"): "Exodus",
    (None, "Lv"): "Leviticus",
    (None, "Lév"): "Leviticus",
    (None, "Nb"): "Numbers",
    (None, "Nomb"): "Numbers",
    (None, "Dt"): "Deuteronomy",
    (None, "Deut"): "Deuteronomy",
    # Historical
    (None, "Jos"): "Joshua",
    (None, "Jg"): "Judges",
    (None, "Juges"): "Judges",
    (None, "Rt"): "Ruth",
    (None, "Ruth"): "Ruth",
    ("1", "S"): "1 Samuel",
    ("I", "Sam"): "1 Samuel",
    ("2", "S"): "2 Samuel",
    ("II", "Sam"): "2 Samuel",
    ("1", "R"): "1 Kings",
    ("I", "Rois"): "1 Kings",
    ("2", "R"): "2 Kings",
    ("II", "Rois"): "2 Kings",
    ("1", "Ch"): "1 Chronicles",
    ("I", "Chr"): "1 Chronicles",
    ("2", "Ch"): "2 Chronicles",
    ("II", "Chr"): "2 Chronicles",
    # Renan's spelling; `Chr` was the only form keyed (#577).
    ("I", "Chron"): "1 Chronicles",
    ("II", "Chron"): "2 Chronicles",
    (None, "Chron"): "1 Chronicles",  # ambiguous-bare
    (None, "Esd"): "Ezra",
    (None, "Néh"): "Nehemiah",
    (None, "Neh"): "Nehemiah",
    (None, "Est"): "Esther",
    # Wisdom
    (None, "Jb"): "Job",
    (None, "Job"): "Job",
    (None, "Ps"): "Psalms",
    (None, "Pr"): "Proverbs",
    (None, "Prov"): "Proverbs",
    (None, "Ec"): "Ecclesiastes",
    (None, "Eccl"): "Ecclesiastes",
    (None, "Ct"): "Song of Songs",
    (None, "Cant"): "Song of Songs",
    # Major prophets
    (None, "Is"): "Isaiah",
    (None, "Isaïe"): "Isaiah",
    (None, "Jr"): "Jeremiah",
    (None, "Jér"): "Jeremiah",
    (None, "Lm"): "Lamentations",
    (None, "Lam"): "Lamentations",
    (None, "Ez"): "Ezekiel",
    (None, "Éz"): "Ezekiel",
    (None, "Dn"): "Daniel",
    (None, "Dan"): "Daniel",
    # Minor prophets
    (None, "Os"): "Hosea",
    (None, "Osée"): "Hosea",
    (None, "Jl"): "Joel",
    (None, "Joël"): "Joel",
    (None, "Am"): "Amos",
    (None, "Ab"): "Obadiah",
    (None, "Abd"): "Obadiah",
    (None, "Jon"): "Jonah",
    (None, "Mi"): "Micah",
    (None, "Mich"): "Micah",
    (None, "Na"): "Nahum",
    (None, "Ha"): "Habakkuk",
    (None, "Hab"): "Habakkuk",
    (None, "So"): "Zephaniah",
    (None, "Soph"): "Zephaniah",
    (None, "Ag"): "Haggai",
    (None, "Agg"): "Haggai",
    (None, "Za"): "Zechariah",
    (None, "Zach"): "Zechariah",
    (None, "Ml"): "Malachi",
    (None, "Mal"): "Malachi",
    # Apocrypha (Sacy is a Catholic Bible — deuterocanon included)
    (None, "Tb"): "Tobit",
    (None, "Tob"): "Tobit",
    (None, "Jdt"): "Judith",
    (None, "Sg"): "Wisdom",
    (None, "Sap"): "Wisdom",
    (None, "Si"): "Sirach",
    (None, "Sir"): "Sirach",
    (None, "Eccli"): "Sirach",
    (None, "Ba"): "Baruch",
    (None, "Bar"): "Baruch",
    ("1", "M"): "1 Maccabees",
    ("I", "Macc"): "1 Maccabees",
    ("2", "M"): "2 Maccabees",
    ("II", "Macc"): "2 Maccabees",
    # Gospels + Acts
    (None, "Mt"): "Matthew",
    (None, "Matth"): "Matthew",
    (None, "Mc"): "Mark",
    (None, "Marc"): "Mark",
    (None, "Lc"): "Luke",
    (None, "Luc"): "Luke",
    (None, "Jn"): "John",
    (None, "Jean"): "John",
    (None, "Ac"): "Acts",
    (None, "Act"): "Acts",
    # Pauline epistles
    (None, "Rm"): "Romans",
    (None, "Rom"): "Romans",
    ("1", "Co"): "1 Corinthians",
    ("I", "Cor"): "1 Corinthians",
    ("2", "Co"): "2 Corinthians",
    ("II", "Cor"): "2 Corinthians",
    (None, "Co"): "1 Corinthians",  # ambiguous-bare
    (None, "Ga"): "Galatians",
    (None, "Gal"): "Galatians",
    (None, "Ep"): "Ephesians",
    (None, "Eph"): "Ephesians",
    (None, "Ph"): "Philippians",
    (None, "Phil"): "Philippians",
    (None, "Col"): "Colossians",
    ("1", "Th"): "1 Thessalonians",
    ("I", "Thess"): "1 Thessalonians",
    ("2", "Th"): "2 Thessalonians",
    ("II", "Thess"): "2 Thessalonians",
    ("1", "Tm"): "1 Timothy",
    ("I", "Tim"): "1 Timothy",
    ("2", "Tm"): "2 Timothy",
    ("II", "Tim"): "2 Timothy",
    (None, "Tt"): "Titus",
    (None, "Tit"): "Titus",
    (None, "Phm"): "Philemon",
    (None, "Philém"): "Philemon",
    (None, "He"): "Hebrews",
    (None, "Héb"): "Hebrews",
    # Catholic epistles
    (None, "Jc"): "James",
    (None, "Jacq"): "James",
    (None, "Jac"): "James",
    ("1", "P"): "1 Peter",
    ("I", "Pierre"): "1 Peter",
    ("2", "P"): "2 Peter",
    ("II", "Pierre"): "2 Peter",
    ("1", "Jn"): "1 John",
    ("I", "Jean"): "1 John",
    ("2", "Jn"): "2 John",
    ("II", "Jean"): "2 John",
    ("3", "Jn"): "3 John",
    ("III", "Jean"): "3 John",
    (None, "Jude"): "Jude",
    (None, "Jud"): "Jude",
    # Revelation
    (None, "Ap"): "Revelation",
    (None, "Apoc"): "Revelation",
}

# The names in full, and Renan's longer abbreviations. The table above is
# all short forms, so "Exode, xxi, 3" and "I Macch., ix, 23" named no book:
# 620 cites were missed against 1,888 found, measured over every `fra`
# chunk on 2026-12-23 (#1046). OCR spellings of the same names ("Mattli",
# "Pelri") are left out on purpose.
_LEXICON_FR.update(
    {
        (None, name): book
        for book, names in {
            "Genesis": ("Genèse",),
            "Exodus": ("Exode", "Exod"),
            "Leviticus": ("Lévitique", "Lévit"),
            "Numbers": ("Nombres",),
            "Deuteronomy": ("Deutéronome",),
            "Joshua": ("Josué",),
            "Nehemiah": ("Néhémie",),
            "Esther": ("Esther",),
            "Psalms": ("Psaume", "Psaumes"),
            "Proverbs": ("Proverbes",),
            "Ecclesiastes": ("Ecclésiaste",),
            "Jeremiah": ("Jérémie", "Jérém"),
            "Lamentations": ("Lamentations",),
            "Ezekiel": ("Ézéchiel", "Ezéchiel", "Ézéch", "Ezéch"),
            "Daniel": ("Daniel",),
            "Amos": ("Amos",),
            "Obadiah": ("Abdias",),
            "Jonah": ("Jonas",),
            "Micah": ("Michée",),
            "Nahum": ("Nahum",),
            "Habakkuk": ("Habacuc",),
            "Zephaniah": ("Sophonie",),
            "Haggai": ("Aggée",),
            "Zechariah": ("Zacharie",),
            "Malachi": ("Malachie",),
            "Tobit": ("Tobie",),
            "Judith": ("Judith",),
            "Wisdom": ("Sagesse",),
            "Sirach": ("Ecclésiastique",),
            "Baruch": ("Baruch",),
            "Matthew": ("Matthieu",),
            "Acts": ("Actes",),
            "Romans": ("Romains",),
            "Galatians": ("Galates",),
            "Ephesians": ("Éphésiens",),
            "Philippians": ("Philippiens",),
            "Colossians": ("Colossiens",),
            "Titus": ("Tite",),
            "Hebrews": ("Hébreux", "Hebr"),
            "James": ("Jacques",),
            "Revelation": ("Apocalypse",),
            # `_AMBIGUOUS_BARE_FR` has these two: III and IV Esdras are
            # apocryphal books, which Renan cites beside Ezra.
            "Ezra": ("Esdras", "Esdr"),
        }.items()
        for name in names
    }
)
# Numbered books: the ordinal is required, so a bare "Corinthiens" names
# neither epistle. `I Esdras` is Ezra in the numbering that has a III and IV.
_LEXICON_FR.update(
    {
        (ordinal, name): f"{number} {book}"
        for book, names in {
            "Samuel": ("Samuel",),
            "Chronicles": ("Chroniques",),
            "Maccabees": ("Macch", "Machabées"),
            "Corinthians": ("Corinthiens",),
            "Thessalonians": ("Thessaloniciens",),
            "Timothy": ("Timothée",),
            "Peter": ("Pétri", "Petri"),
        }.items()
        for name in names
        for ordinal, number in (("I", 1), ("II", 2))
    }
)
_LEXICON_FR.update({("I", "Esdras"): "Ezra", ("I", "Esdr"): "Ezra"})

# Descartes cites an epistle as "la première aux Corinthiens" (#1044).
_ORDINAL_WORDS_FR = {"première": 1, "seconde": 2, "deuxième": 2}
_LEXICON_FR.update(
    {
        (word, name): f"{number} {book}"
        for word, number in _ORDINAL_WORDS_FR.items()
        for name, book in (
            ("Corinthiens", "Corinthians"),
            ("Thessaloniciens", "Thessalonians"),
            ("Timothée", "Timothy"),
        )
    }
)


# Each numbered book was typed in one ordinal style only — `("I","Sam")`
# but no `("1","Sam")`, `("1","Co")` but no `("I","Co")` — so whether a
# cite resolved depended on which half of the table its abbreviation had
# landed in (#577). Generated in both directions rather than typed: a hand
# mirror drifts the first time a book is added to one side only. The same
# move `lexicon.py` makes for Latin.
_ARABIC_FOR_ROMAN = {"I": "1", "II": "2", "III": "3"}
_ROMAN_FOR_ARABIC = {v: k for k, v in _ARABIC_FOR_ROMAN.items()}
_LEXICON_FR.update(
    {
        (twin, abbr): book
        for (prefix, abbr), book in _LEXICON_FR.items()
        if (twin := _ARABIC_FOR_ROMAN.get(prefix or "") or _ROMAN_FOR_ARABIC.get(prefix or ""))
        and (twin, abbr) not in _LEXICON_FR
    }
)

_AMBIGUOUS_BARE_FR: frozenset[str] = frozenset(
    {
        "Co",
        "Cor",
        "Th",
        "Thess",
        "Tm",
        "Tim",
        "P",
        "Pierre",
        "S",
        "Sam",
        "R",
        "Rois",
        "Ch",
        "Chr",
        "Chron",
        "M",
        "Macc",
        "Jude",
        "Jud",
        "Esdras",
        "Esdr",
    }
)


# Optional ordinal before the book. A Roman ordinal may carry a period
# ("III. R. xiii, 2"); an Arabic one may not. "4. Jean, xii, 31" is
# Renan's footnote 4 citing John 12:31 — there is no 4 John — and
# "1. Ch. VI, 22" is footnote 1 citing *chapitre* VI of the book under
# discussion, not 1 Chronicles. Measured over every `fra` chunk on
# 2026-10-07: 113 Arabic prefixes carry the period, all Renan's footnote
# markers (`Jean` 57, `Ch` 56), and 45 do not, all genuine ordinals
# (`Sam` 25, `Rois` 15, `Chron` 3, `Cor` 2). The lookahead keeps the
# first group out of the prefix (#577).
#
# Renan's scans misprint the ordinal as well: `11 Rois`, `Il Sam.`, `H
# Chron.` for II, `l Macch.` for I (#1057). Read only without a period
# ("11. Sam." is footnote 11) and only before the abbreviations below,
# which are no one's name: "il Jean" is a man, not 2 John.
_MISREAD_NUMERALS_FR = {
    "11": "II", "Il": "II", "il": "II", "Ii": "II", "H": "II", "U": "II", "l": "I",
}  # fmt: skip
_MISREAD_FR = rf"(?:{'|'.join(_MISREAD_NUMERALS_FR)})(?=\s+(?:Sam|Rois|Chron|Macc|Cor|Thess|Tim))"
# Renan's scans also break a verse's second digit into a mark (#1061): `1!`
# is 11 in one place and 19 in another, `6"2` is 62, `4'k` is 44 and `1 i`
# 11. A closing quotation mark has no digit after it. French only: a German
# or English sentence can end "Matth. 5, 3!".
_BROKEN_VERSE_FR = re.compile(r""" ?!|"\d|['’][^\W\d_]| i\b""")
_PREFIX_FR = rf"(?:\b(?P<prefix>I{{1,3}}V?|[1-3](?!\s*\.)|{_MISREAD_FR})\s*\.?\s*)?"


# The letters of a book name after its capital. `ï` and `ë` were missing,
# which made the `Isaïe` and `Joël` entries unreachable (#1046). The length
# limit covers "Thessaloniciens"; the lexicon does the real filtering.
_NAME_FR = r"[A-Za-zéèàçïë]"
_NAME_MAX_FR = 14

# "Pseudo-Abdias, I, 16" and "Ascension d'Isaïe, iv, 2" cite apocrypha, not
# the prophets they are named after. OCR turns the P of Pseudo into `l'`.
_NOT_APOCRYPHAL_FR = r"(?<!seudo-)(?<!Ascension d['’])"


# French regex tolerates BOTH "Rom 1, 18" (comma) AND "Rom 1:18" (colon)
# because Pascal mixes the two conventions across his work.
_CITE_RE_FR = re.compile(
    _PREFIX_FR + rf"\b{_NOT_APOCRYPHAL_FR}(?P<abbr>[A-ZÉÈÀ]{_NAME_FR}{{1,{_NAME_MAX_FR}}})\.?"
    r"\s+"
    r"(?P<chap>\d{1,3})"
    r"\s*[,:]\s*"  # comma OR colon
    r"(?P<verse>\d{1,3})"
    r"(?:\s*[-–]\s*\d{1,3})?"
)


@dataclass(frozen=True)
class ScriptureCiteRuleFr(BaseScriptureCiteRule):
    """French scripture-citation rule (Sacy target).

    Used by Pascal/Rousseau rule modules. Tolerates both comma- and
    colon-separated chapter:verse forms because Pascal mixes them
    across the Pensées."""

    name: str = "scripture_cite_sacy_fr"
    target_author: str = "Sacy"
    langs: tuple[str, ...] = ("fra",)

    lexicon: ClassVar[dict[tuple[str | None, str], str]] = _LEXICON_FR
    misread_numerals: ClassVar[Mapping[str, str]] = _MISREAD_NUMERALS_FR
    broken_verse: ClassVar[re.Pattern[str] | None] = _BROKEN_VERSE_FR
    cite_re: ClassVar[re.Pattern[str]] = _CITE_RE_FR
    ambiguous_bare: ClassVar[frozenset[str]] = _AMBIGUOUS_BARE_FR


# 19th-c French scholarly convention (Renan's citations): a comma
# after the book name and the CHAPTER in lowercase Roman — "Luc,
# xxiii, 34", "Matth., xxvi, 39". `_parse_cite_num` in the base rule
# converts the Roman token; the lexicon gate on the book abbreviation
# keeps stray letter-runs from firing (a match needs a recognized
# book name AND a following digit verse).
def _cite_re_fr_roman(min_abbr: int) -> re.Pattern[str]:
    return re.compile(
        # Chapters appear in lowercase ("Luc, xxiii") AND uppercase
        # ("Matth., XXIV") roman — the two alternates below don't allow
        # mixed case (mixed-case runs are OCR noise). Verses stay
        # digits-only: a roman verse group would swallow French "il"
        # ("Marc, ii, il dit…" → Mark 2:49).
        _PREFIX_FR
        + rf"\b{_NOT_APOCRYPHAL_FR}(?P<abbr>[A-ZÉÈÀ]{_NAME_FR}{{{min_abbr - 1},{_NAME_MAX_FR}}})\.?,?"
        r"\s+"
        r"(?P<chap>\d{1,3}|[ivxlc]{1,7}|[IVXLC]{1,7})"
        r"\s*[,:.]\s*"
        r"(?P<verse>\d{1,3})"
        r"(?:\s*[-–]\s*\d{1,3})?"
    )


_CITE_RE_FR_ROMAN = _cite_re_fr_roman(min_abbr=2)


# "Juges, ch. xi, 13", "Néhémie (ch. vii)", "Ecclésiaste, chap. VIII ,
# vers. 17": a word for the chapter between the book and its number (#1044).
# The word is what licenses a chapter with no verse, which the pattern above
# refuses. `ch.` must be lowercase: Renan's "1. Ch. VI, 22" is a chapter of
# whatever book he is discussing.
_ORDINAL_WORD_PREFIX_FR = (
    rf"(?:\b(?P<prefix>I{{1,3}}V?|[1-3](?!\s*\.)|{_MISREAD_FR}|(?:{'|'.join(_ORDINAL_WORDS_FR)})(?=\s+(?:aux|à)\s))"
    r"\s*\.?\s*(?:(?:aux|à)\s+)?)?"
)
_CHAPTER_WORD_RE_FR = re.compile(
    _ORDINAL_WORD_PREFIX_FR
    + rf"\b{_NOT_APOCRYPHAL_FR}(?P<abbr>[A-ZÉÈÀ]{_NAME_FR}{{1,{_NAME_MAX_FR}}})\.?"
    r"\s*(?:[,(]\s*)?"
    r"(?:ch(?:ap)?\.|chapitre\b)\s*"
    r"(?P<chap>\d{1,3}|[ivxlc]{1,7}|[IVXLC]{1,7})\b"
    r"(?:\s*,\s*(?:(?:v(?:ers)?\.|verset)\s*)?(?P<verse>\d{1,3})\b(?:\s*[-–]\s*\d{1,3})?)?"
)


@dataclass(frozen=True)
class ScriptureCiteRuleFrRoman(BaseScriptureCiteRule):
    """French rule accepting Roman-numeral chapters and a comma after
    the book abbreviation — the 19th-c convention Renan uses
    throughout (Vie de Jésus, L'Antéchrist, Histoire du peuple
    d'Israël). It also reads a chapter introduced by a word ("Juges,
    ch. xi"), with or without a verse."""

    name: str = "scripture_cite_sacy_fr_roman"
    target_author: str = "Sacy"
    langs: tuple[str, ...] = ("fra",)

    lexicon: ClassVar[dict[tuple[str | None, str], str]] = _LEXICON_FR
    misread_numerals: ClassVar[Mapping[str, str]] = _MISREAD_NUMERALS_FR
    broken_verse: ClassVar[re.Pattern[str] | None] = _BROKEN_VERSE_FR
    cite_re: ClassVar[re.Pattern[str]] = _CITE_RE_FR_ROMAN
    chapter_word_re: ClassVar[re.Pattern[str]] = _CHAPTER_WORD_RE_FR
    ambiguous_bare: ClassVar[frozenset[str]] = _AMBIGUOUS_BARE_FR

    def scan(self, chunk: ChunkInfo) -> Iterable[Candidate]:
        yield from super().scan(chunk)
        if chunk.lang in self.langs and chunk.author != self.target_author:
            yield from self._scan_pattern(chunk, self.chapter_word_re)


# The Vulgate numbers the four books of Kings straight through: its I–II
# Rois are 1–2 Samuel, its III–IV Rois are 1–2 Kings. Sacy, Port-Royal's
# Bible, keeps that numbering, and so does Pascal, who read it: "I.R. xv,
# 22" is "obedience is better than sacrifice", 1 Sam 15:22, and "III. R.
# xiii, 2" is the prophecy against Jeroboam's altar, 1 Kgs 13:2.
# `_LEXICON_FR` is Renan's convention, where `I Sam.` is Samuel and `I
# Rois` is 1 Kings — right for him and wrong for Pascal, so the override
# is a second table, not an edit of the first (#808).
#
# Pascal also abbreviates Rois to one letter ("III. R. xiii, 2", "I.R. xv,
# 22"). The shared pattern requires two, so every one-letter key in
# `_LEXICON_FR` (`1 R`, `2 S`, `1 P`, `1 M`) is unreachable from it.
# Widened here only: over every other `fra` chunk the one-letter pattern
# finds 0 cites (2026-12-20), so the shared one gains nothing by it.
_VULGATE_KINGS_FR = (
    ("I", "1", "1 Samuel"),
    ("II", "2", "2 Samuel"),
    ("III", "3", "1 Kings"),
    ("IV", "4", "2 Kings"),
)
_LEXICON_FR_VULGATE: dict[tuple[str | None, str], str] = {
    **_LEXICON_FR,
    **{
        (prefix, abbr): book
        for roman, arabic, book in _VULGATE_KINGS_FR
        for prefix in (roman, arabic)
        for abbr in ("R", "Rois")
    },
}


@dataclass(frozen=True)
class ScriptureCiteRuleFrRomanVulgate(ScriptureCiteRuleFrRoman):
    """`ScriptureCiteRuleFrRoman` for an author who numbers Kings as the
    Vulgate does — Pascal. The same pattern, so Arabic and Roman chapters
    both read, except that it admits a one-letter abbreviation ("III. R.");
    otherwise only the Kings keys differ."""

    name: str = "scripture_cite_sacy_fr_roman_vulgate"

    lexicon: ClassVar[dict[tuple[str | None, str], str]] = _LEXICON_FR_VULGATE
    cite_re: ClassVar[re.Pattern[str]] = _cite_re_fr_roman(min_abbr=1)


_VERNACULAR_RULES: dict[str, tuple[tuple[type[BaseScriptureCiteRule], str], ...]] = {
    "deu": ((ScriptureCiteRuleDe, "de"), (ScriptureCiteRuleDeRoman, "de_roman")),
    "eng": ((ScriptureCiteRuleEn, "en"), (ScriptureCiteRuleEnRoman, "en_roman")),
    "fra": ((ScriptureCiteRuleFr, "fr"), (ScriptureCiteRuleFrRoman, "fr_roman")),
}


def default_scripture_rules(
    prefix: str, langs: Iterable[str] | None = None
) -> tuple[BaseScriptureCiteRule, ...]:
    """Standard vernacular scripture cite rules for 19th-c authors.

    Both shapes (Arabic- and Roman-numeral chapters) for each of ``langs``,
    the languages the author's text is in. Naming them keeps rules that
    could never fire out of the set (#1015). Omit it to get all three
    languages: every rule is lang-gated, so the extra ones are only idle."""

    wanted = tuple(_VERNACULAR_RULES if langs is None else langs)
    unknown = [lang for lang in wanted if lang not in _VERNACULAR_RULES]
    if unknown:
        raise ValueError(f"no scripture cite rules for {', '.join(unknown)}")
    return tuple(
        rule(name=f"{prefix}_scripture_cite_{suffix}")
        for lang in wanted
        for rule, suffix in _VERNACULAR_RULES[lang]
    )
