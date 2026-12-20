"""`derive.layered`: a special's values over a group's over the default's (RULES-LAYERED RL9)."""

from fransys_model.derive import layered

TABLE = {
    "far_rung": False,
    "beside_upright": False,
    "gap": 8,
    "group": {"terminal": {"far_rung": True, "beside_upright": False}},
    "special": {"point_text": {"beside_upright": True}},
}


def test_a_group_takes_its_own_values_over_the_defaults_and_any_other_keeps_them() -> None:
    assert layered(TABLE, "terminal") == {"far_rung": True, "beside_upright": False, "gap": 8}
    assert layered(TABLE, "device") == {"far_rung": False, "beside_upright": False, "gap": 8}


def test_a_special_takes_its_values_over_the_groups_and_an_unnamed_one_changes_nothing() -> None:
    assert layered(TABLE, "terminal", "point_text") == {"far_rung": True, "beside_upright": True, "gap": 8}
    assert layered(TABLE, "terminal", "no-such") == layered(TABLE, "terminal")
