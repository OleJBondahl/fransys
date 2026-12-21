"""A consumer reads what each part declares from a parts-only build (decision model-0165).

Built through the facade from `examples/demo-parts`, no design: a coil, a supply and a
function-less part each have rows, and `profile_of` is the same function layout reads.
"""

import fransys as fr
import pytest
from _factory import built

import fransys_model.layout
from fransys_model import derive as model_derive


@pytest.fixture(scope="module")
def rows() -> dict[tuple[str, str], model_derive.PartFunctionRow]:
    """Every row of the demo library, by (mpn, function name)."""
    model = built(fr.parts("demo_parts")).model
    return {(row.mpn, row.name): row for row in model_derive.part_function_rows(model)}


def test_a_coil_has_a_row_with_its_kind(rows) -> None:
    """The relay's coil row names the kind and states no rating."""
    row = rows[("DEMO-CTR-3P-24", "coil")]
    assert row.kind is fr.derive.FunctionKind.COIL
    assert row.rating is None


def test_a_supply_has_a_row_with_its_rating(rows) -> None:
    """The controller's field supply carries its stated DC current."""
    row = rows[("DEMO-CTRL-8", "supply_field")]
    assert row.kind is fr.derive.FunctionKind.SUPPLY
    assert row.rating is not None
    assert row.rating.current[0].nom == fr.elecdef.Unit.A(10)


def test_a_function_less_part_has_one_row_with_the_parts_rating(rows) -> None:
    """A fuse link has no function: template and kind are `None`, the rating is the part's."""
    row = rows[("DEMO-FUSE-LINK-4A-T", "")]
    assert (row.template, row.kind) == (None, None)
    assert row.rating is not None
    assert row.rating.current[0].nom == fr.elecdef.Unit.A(4)


def test_profile_of_is_the_layout_reader() -> None:
    """`fransys_model.layout.profile_of` gives the house profile here (not on `fr.derive`)."""
    model = built(fr.parts("demo_parts")).model
    assert not hasattr(fr.derive, "profile_of")
    assert fransys_model.layout.profile_of(model).key == ("house", "profile")


def test_a_row_names_whether_its_rating_is_the_functions_own_or_the_parts(rows) -> None:
    """The VFD's input states its own rating; its output inherits the part's; each row points at that record's line."""
    own, inherited = rows[("DEMO-VFD-4KW", "input")], rows[("DEMO-VFD-4KW", "output")]
    assert (own.rating_from, own.rating_origin.line) == (model_derive.RatingFrom.FUNCTION, 22)
    assert (inherited.rating_from, inherited.rating_origin.line) == (model_derive.RatingFrom.PART, 10)
    assert own.rating_origin.file == inherited.rating_origin.file


def test_a_row_with_no_rating_has_no_source(rows) -> None:
    """The relay's coil states none, and neither does its part."""
    row = rows[("DEMO-CTR-3P-24", "coil")]
    assert (row.rating_from, row.rating_origin) == (None, None)


def test_a_row_shows_the_operating_envelope_its_function_states(rows) -> None:
    """The controller's field supply states a 24 V window; the relay coil states none."""
    stated, none = rows[("DEMO-CTRL-8", "supply_field")], rows[("DEMO-CTR-3P-24", "coil")]
    assert stated.operating is not None
    assert stated.operating.voltage[0].nom == fr.elecdef.Unit.V(24)
    assert none.operating is None
