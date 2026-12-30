"""`change_identity` renders the three identity shapes of a `Change` bullet (reports-0004)."""

import pytest

from fransys_model.derive.baseline import Change, change_clause, change_identity


def test_a_unit_is_its_instance_and_name() -> None:
    assert change_identity("units", ("u1", "Pump")) == "`u1` (Pump)"


@pytest.mark.parametrize("section", ["conductors", "mates"])
def test_a_conductor_or_a_mate_is_between_its_two_ends(section: str) -> None:
    assert change_identity(section, ("a", "b")) == "between `a` and `b`"


def test_any_other_section_is_one_backticked_subject() -> None:
    assert change_identity("items", ("x",)) == "`x`"


@pytest.mark.parametrize(
    ("section", "field", "before", "after", "text"),
    [
        ("facts", "cover", "9f", "none", "cover changed"),
        ("facts", "x1 connector", '{"poles":4,"body":null}', '{"poles":6,"body":"A"}', "x1 connector poles 4 → 6; x1 connector body added"),
        ("facts", "fits", '{"pin":"1"}; {"pin":"2"}', '{"pin":"1"}', "fits 2 removed"),
        ("facts", "lamp_rating", "", '{"voltage":[]}', "lamp rating added"),
        (
            "facts",
            "rating",
            '{"at":{"items":[{"$class":"a.B","value":"AC"}]},"n":1}',
            '{"at":{"items":[{"$class":"a.B","value":"DC"}]},"n":1}',
            "rating at AC → DC",
        ),
        ("facts", "eng_max", '"100"', '"200"', "eng max 100 → 200"),
        ("facts", "description", "{see note", "none", "description {see note → none"),
        ("boundary", "rating.overvoltage_category", '"II"', '"III"', "rating overvoltage category II → III"),
        ("facts", "kind", '{"$class":"a.B","value":"AC"}', '{"$class":"a.C","value":"AC"}', "kind changed"),
    ],
)
def test_change_clause_prints_no_digest_and_no_json(section: str, field: str, before: str, after: str, text: str) -> None:
    row = Change(section=section, change="changed", subject="x", field=field, before=before, after=after, parts=("x",), detail="")
    assert change_clause(row) == text
