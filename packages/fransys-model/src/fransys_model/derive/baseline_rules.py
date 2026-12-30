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
# 11: R3691; 12: R4199; 13: R4295; 14: R4418; 15: R4581; 16: R4760; 17: R4815; 18: R5167; 19: R5444; 20: R4400; 21: R4297; 22: R7352
# 23: R7411; 24: R7462; 25: R7496; 26: R7514; 27: R7541; 28: R7558
KEYED_LISTING_VERSION = 28
FACTS_RULES_VERSION = 25  # this version and newer were cut under today's `ListingRules`
MATES_RULES_VERSION = 24  # from here to `FACTS_RULES_VERSION`, only the facts were not listed
OWN_ROOT_RULES_VERSION = 22  # from here to `MATES_RULES_VERSION`, only the mates were not listed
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
    21,
    22,
    23,
    24,
    25,
    26,
    27,
    KEYED_LISTING_VERSION,
)  # 7 to 12 moved no rule; 13 (R4295), 14 (R4418), 15 (R4581), 16 (R4760), 17 (R4815), 23, 26, 27, 28 move text no ListingRules value reproduces


@dataclass(frozen=True, slots=True)
class ListingRules:
    """One value per listing rule that moved; the default of each is today's rule.

    `holder_designation`: a contact block prints its holder's designation (model-0222, 0.18.2).
    `own_root_designation`: a unit that holds units prints its sole root's designation (R7352).
    """

    holder_designation: bool = True
    own_root_designation: bool = True
    mates: bool = True  # a listing lists its mated connectors (R7462)
    facts: bool = True  # a listing lists its authored facts, core colours and instance names (R7496)


CURRENT = ListingRules()


@dataclass(frozen=True, slots=True)
class RuleRow:
    """The rules in force from the `fransys` release `first` on, up to the next row."""

    first: str
    rules: ListingRules


RULES_BY_RELEASE: tuple[RuleRow, ...] = (
    RuleRow(
        OLDEST_VERIFIABLE,
        ListingRules(holder_designation=False, own_root_designation=False, mates=False, facts=False),
    ),
    RuleRow("0.18.2", ListingRules(own_root_designation=False, mates=False, facts=False)),
    RuleRow("0.19.10", ListingRules(own_root_designation=False, mates=False, facts=False)),
)


def version_key(text: str) -> tuple[int, ...]:
    """`text`'s integer parts, so `0.13.14` sorts after `0.13.8`; `()` when it has none."""
    return tuple(int(part) for part in re.findall(r"\d+", text)[:3])


def listing_rules(listing_version: int, fransys_version: str) -> ListingRules | None:
    """The rules a version-`listing_version` listing cut by `fransys_version` was written under.

    `None` when no row covers it: a release older than `OLDEST_VERIFIABLE`, an unreadable
    version, or a listing version not in `READABLE_LISTING_VERSIONS`. Today's rules from
    `FACTS_RULES_VERSION` on, whatever release wrote it; never by default for an older one.
    """
    key = version_key(fransys_version)
    if listing_version not in READABLE_LISTING_VERSIONS or not key or key < version_key(OLDEST_VERIFIABLE):
        return None
    if listing_version >= FACTS_RULES_VERSION:
        return CURRENT
    if listing_version >= MATES_RULES_VERSION:
        return ListingRules(facts=False)
    if listing_version >= OWN_ROOT_RULES_VERSION:
        return ListingRules(mates=False, facts=False)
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
        # no row holds today's value of a rule that moved with no release row (R7352 add.1)
        first = next((r.first for r in RULES_BY_RELEASE if getattr(r.rules, field.name) == want), "a release after 0.28.0")
        if first not in moved:
            moved.append(first)
    return " and ".join(sorted(moved, key=version_key))


def holder_rule_release() -> str:
    """The release that moved the holder rule (a contact block prints its holder's designation)."""
    return next(row.first for row in RULES_BY_RELEASE if row.rules.holder_designation)
