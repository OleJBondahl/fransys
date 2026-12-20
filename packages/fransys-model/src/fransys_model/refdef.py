"""Door to the family library `refdef` (spec LIB-ADOPT R1): the names a reader needs."""

from refdef import STANDARD, Aspect, ClassEntry, Designation, Issue, IssueCode, Level, Parsed, allocate, check, lowest_free, parse
from refdef.level import coded_split

__all__ = [
    "STANDARD",
    "Aspect",
    "ClassEntry",
    "Designation",
    "Issue",
    "IssueCode",
    "Level",
    "Parsed",
    "allocate",
    "check",
    "coded_split",
    "level_of",
    "lowest_free",
    "parse",
]


def level_of(aspect: Aspect, text: str) -> Level:
    """The `Level` a written name is: a code like `K1` (`K01` is `K1`) or a plain label; refdef refuses the rest with TypeError.

    The one str-to-`Level` step; a tag, a scope name and a pinned text all go through it.
    """
    split = coded_split(text)
    return Level(aspect, label=text) if split is None else Level(aspect, split[0], int(split[1]))
