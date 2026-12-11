"""The one resolver of a layered value table: a group's values over the default's (RULES-LAYERED RL9)."""

from typing import cast
lazy from collections.abc import Mapping

__all__ = ["layered"]


def layered[V](table: Mapping[str, V], group: str) -> dict[str, V]:
    """The values of `table` for `group`: the default's keys, with those of `table["group"][group]` over them.

    `group` is a value of the default's `group_by` fact, such as `item_kind(model, item).value`; one with no table keeps the defaults.
    """
    groups = cast("Mapping[str, Mapping[str, V]]", table.get("group", {}))
    return {k: v for k, v in table.items() if k != "group"} | dict(groups.get(group, dict[str, V]()))
