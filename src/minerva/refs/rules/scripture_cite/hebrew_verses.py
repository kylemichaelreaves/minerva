"""The verses Sacy and the Vulgate number otherwise than the Hebrew Bible,
outside the Psalms (#1050, #1067).

Sacy follows the Vulgate, which starts some chapters earlier or later than
the Hebrew does: Hebrew Joel 3:1 is Sacy's 2:28. Between those places the
two number alike, so the table holds only the ranges that differ.

Derived by aligning every verse of the Hebrew Bible with Sacy's, using the
embeddings in the index, and then read against both texts. Sacy also
divides a few single verses differently (Amos 6:10 is his 6:10-11). Those
are listed only where a whole range moves; a verse he splits stays on its
first half. The Psalms are not here: they need a published table (#1029).
"""

from __future__ import annotations

# ``{book: ((Hebrew chapter, first verse, last verse, Sacy chapter, the
# Sacy verse the first one is), …)}``.
RANGES: dict[str, tuple[tuple[int, int, int, int, int], ...]] = {
    "Gen": (
        (5, 32, 32, 5, 31),
        (32, 1, 1, 31, 55),
        (32, 2, 33, 32, 1),
        (49, 32, 33, 49, 31),
        (50, 23, 26, 50, 22),
    ),
    "Exod": (
        (7, 26, 29, 8, 1),
        (8, 1, 28, 8, 5),
        (21, 37, 37, 22, 1),
        (22, 1, 30, 22, 2),
        (39, 22, 28, 39, 20),
        (39, 29, 38, 39, 28),
        (40, 14, 14, 40, 13),
        (40, 15, 38, 40, 13),
    ),
    "Lev": ((5, 20, 26, 6, 1), (6, 1, 23, 6, 8), (26, 46, 46, 26, 45)),
    "Num": (
        (11, 35, 35, 11, 34),
        (12, 16, 16, 13, 1),
        (13, 1, 33, 13, 2),
        (15, 16, 18, 15, 15),
        (17, 1, 15, 16, 36),
        (17, 16, 28, 17, 1),
        (20, 29, 29, 20, 30),
        (25, 19, 19, 26, 1),
        (27, 4, 8, 27, 3),
    ),
    "Deut": (
        (13, 1, 1, 12, 32),
        (13, 2, 19, 13, 1),
        (23, 1, 1, 22, 30),
        (23, 2, 26, 23, 1),
        (28, 69, 69, 29, 1),
        (29, 1, 28, 29, 2),
    ),
    "Josh": (
        (4, 24, 24, 4, 25),
        (5, 15, 15, 5, 16),
        (21, 38, 38, 21, 37),
        (21, 39, 39, 21, 37),
        (21, 40, 45, 21, 38),
    ),
    "Judg": ((21, 25, 25, 21, 24),),
    "1Sam": ((21, 1, 1, 20, 43), (21, 2, 16, 21, 1)),
    "2Sam": ((19, 1, 1, 18, 33), (19, 2, 44, 19, 1)),
    "1Kgs": ((5, 1, 14, 4, 21), (5, 15, 32, 5, 1)),
    "2Kgs": ((12, 1, 1, 11, 21), (12, 2, 22, 12, 1)),
    "1Chr": (
        (5, 27, 41, 6, 1),
        (6, 1, 66, 6, 16),
        (11, 47, 47, 11, 46),
        (12, 5, 41, 12, 4),
        (20, 8, 8, 20, 7),
    ),
    "2Chr": (
        (1, 18, 18, 2, 1),
        (2, 1, 17, 2, 2),
        (13, 23, 23, 14, 1),
        (14, 1, 14, 14, 2),
    ),
    "Neh": (
        (3, 31, 32, 3, 30),
        (3, 33, 38, 4, 1),
        (4, 1, 17, 4, 7),
        (7, 68, 72, 7, 69),
        (10, 1, 1, 9, 38),
        (10, 2, 40, 10, 1),
        (12, 34, 47, 12, 33),
    ),
    "Job": (
        (16, 5, 22, 16, 6),
        (40, 1, 5, 39, 31),
        (40, 6, 32, 40, 1),
        (41, 1, 1, 40, 28),
        (41, 2, 26, 41, 1),
        (42, 17, 17, 42, 16),
    ),
    "Eccl": ((6, 12, 12, 7, 1), (7, 1, 29, 7, 2)),
    "Song": (
        (1, 2, 17, 1, 1),
        (6, 1, 1, 5, 17),
        (6, 2, 12, 6, 1),
        (7, 1, 1, 6, 12),
        (7, 2, 14, 7, 1),
    ),
    "Isa": ((8, 23, 23, 9, 1), (9, 1, 20, 9, 2), (45, 24, 25, 45, 25), (64, 1, 11, 64, 2)),
    "Jer": ((8, 23, 23, 9, 1), (9, 1, 25, 9, 2), (37, 5, 21, 37, 4)),
    "Ezek": ((2, 10, 10, 2, 9), (21, 1, 5, 20, 45), (21, 6, 37, 21, 1)),
    "Dan": ((3, 24, 33, 3, 91), (6, 1, 1, 5, 31), (6, 2, 29, 6, 1)),
    "Hos": (
        (2, 1, 2, 1, 10),
        (2, 3, 25, 2, 1),
        (12, 1, 1, 11, 12),
        (12, 2, 15, 12, 1),
    ),
    "Joel": ((3, 1, 5, 2, 28), (4, 1, 21, 3, 1)),
    "Amos": ((6, 11, 14, 6, 12),),
    "Mic": ((4, 14, 14, 5, 1), (5, 1, 10, 5, 2)),
    "Nah": ((2, 1, 1, 1, 15), (2, 2, 14, 2, 1)),
    "Hag": ((1, 15, 15, 2, 1), (2, 1, 23, 2, 2)),
    "Zech": ((2, 1, 4, 1, 18), (2, 5, 17, 2, 1)),
    "Mal": ((3, 19, 24, 4, 1),),
}


def to_sacy(book: str, chap: int, verse: int) -> tuple[int, int]:
    """Sacy's ``(chapter, verse)`` for a Hebrew-numbered one. ``book`` is
    the SBL abbreviation."""

    for hebrew, first, last, sacy, start in RANGES.get(book, ()):
        if chap == hebrew and first <= verse <= last:
            return sacy, start + verse - first
    return chap, verse


def to_vulgate(book: str, chap: int, verse: int) -> tuple[int, int]:
    """The Vulgate's ``(chapter, verse)`` for a Hebrew-numbered one. Sacy's,
    except in Isaiah 45, where Sacy splits verse 23 and the Vulgate does not."""

    if (book, chap) == ("Isa", 45):
        return chap, verse
    return to_sacy(book, chap, verse)
