"""The listing rules a stored version-1 listing was cut under (LS2, model-0289).

A listing is compared under the rules of the release that cut it, read from that release's
`fransys` version. `ListingRules` holds one value per rule that moved; `RULES_BY_RELEASE` says
which release moved which. `listing(model, unit, rules=...)` passes each value to the ONE derive
function that governs the text: this module copies no rule.
"""

import re
from dataclasses import dataclass, fields

OLDEST_VERIFIABLE = "0.13.8"
LAST_GAUGE_LISTING_VERSION = 16  # 17 (R4815) stores the conductor cross-section as `cross_section_mm2`, 6 to 16 as `gauge_mm2`
# keyed rows, no mate or harness line (0405); schema 25 to 29 (0442 to 0449);
# 11: R3691; 12: R4199; 13: R4295; 14: R4418; 15: R4581; 16: R4760; 17: R4815; 18: R5167; 19: R5444; 20: R4400; 21: R4297
KEYED_LISTING_VERSION = 21
READABLE_LISTING_VERSIONS = (
    6,
    7,
    8,
    9,
    10,
    11,
    12,
    13,
    14,
    15,
    16,
    17,
    20,
    KEYED_LISTING_VERSION,
)  # 7 to 12 moved no rule; 13 (R4295), 14 (R4418), 15 (R4581), 16 (R4760), 17 (R4815) move text no ListingRules value reproduces


@dataclass(frozen=True, slots=True)
class ListingRules:
    """One value per listing rule that moved; the default of each is today's rule.

    `holder_designation`: a contact block prints its holder's designation (model-0222, 0.18.2).
    """

    holder_designation: bool = True


CURRENT = ListingRules()


@dataclass(frozen=True, slots=True)
class RuleRow:
    """The rules in force from the `fransys` release `first` on, up to the next row."""

    first: str
    rules: ListingRules


RULES_BY_RELEASE: tuple[RuleRow, ...] = (
    RuleRow(
        OLDEST_VERIFIABLE,
        ListingRules(holder_designation=False),
    ),
    RuleRow("0.18.2", CURRENT),
    RuleRow("0.19.10", CURRENT),
)


def version_key(text: str) -> tuple[int, ...]:
    """`text`'s integer parts, so `0.13.14` sorts after `0.13.8`; `()` when it has none."""
    return tuple(int(part) for part in re.findall(r"\d+", text)[:3])


def listing_rules(listing_version: int, fransys_version: str) -> ListingRules | None:
    """The rules a version-`listing_version` listing cut by `fransys_version` was written under.

    `None` when no row covers it: a release older than `OLDEST_VERIFIABLE`, an unreadable
    version, or a listing version the table does not know (only 6 to 21 are). Never the current
    rules by default.
    """
    key = version_key(fransys_version)
    if listing_version not in READABLE_LISTING_VERSIONS or not key or key < version_key(OLDEST_VERIFIABLE):
        return None
    found = RULES_BY_RELEASE[0].rules
    for row in RULES_BY_RELEASE:
        if version_key(row.first) <= key:
            found = row.rules
    return found


def rules_moved_in(stored: ListingRules) -> str:
    """The release(s) that moved each rule `stored` differs on, `"0.18.2 and 0.18.4"` joined."""
    current = CURRENT
    moved = []
    for field in fields(ListingRules):
        want = getattr(current, field.name)
        if getattr(stored, field.name) == want:
            continue
        first = next(r.first for r in RULES_BY_RELEASE if getattr(r.rules, field.name) == want)
        if first not in moved:
            moved.append(first)
    return " and ".join(sorted(moved, key=version_key))


def holder_rule_release() -> str:
    """The release that moved the holder rule (a contact block prints its holder's designation)."""
    return next(row.first for row in RULES_BY_RELEASE if row.rules.holder_designation)
