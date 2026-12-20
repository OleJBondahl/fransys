"""The one resolver of a layered value table: a special's values over a group's over the default's (RULES-LAYERED RL9)."""

from typing import cast
lazy from collections.abc import Mapping

__all__ = ["layered"]


def layered[V](table: Mapping[str, V], group: str, special: str = "") -> dict[str, V]:
    """The values of `table` for `group` and `special`: the default's keys, the group's over them, the special's over those.

    `group` is a value of the default's `group_by` fact, such as `item_kind(model, item).value`; `special` names one entry of
    `table["special"]` that applies to the thing. A name with no table keeps the values below it.
    """
    level = {k: cast("Mapping[str, Mapping[str, V]]", table.get(k, {})) for k in ("group", "special")}
    own = {k: v for k, v in table.items() if k not in level}
    return own | dict(level["group"].get(group, dict[str, V]())) | dict(level["special"].get(special, dict[str, V]()))
