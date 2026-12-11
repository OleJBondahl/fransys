"""`derive.layered`: a group's values over the default's (RULES-LAYERED RL9)."""

from fransys_model.derive import layered

TABLE = {"far_rung": False, "gap": 8, "group": {"terminal": {"far_rung": True}}}


def test_a_group_takes_its_own_values_over_the_defaults_and_any_other_keeps_them() -> None:
    assert layered(TABLE, "terminal") == {"far_rung": True, "gap": 8}
    assert layered(TABLE, "device") == {"far_rung": False, "gap": 8}
