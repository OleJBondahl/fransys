"""A pin is reached through its function; a string marking and a device-level pin are refused (API-AUTHOR-A, B)."""

import ast
from pathlib import Path

import pytest
from fransys_author import AuthorError
from fransys_author.errors import AuthorAttributeError
from fransys_author.surface import design

lazy from fransys_model.kernel import Draft

SOURCE = Path(__file__).parents[1] / "src" / "fransys_author"


def test_a_function_refuses_a_string_pin_and_names_the_typed_spelling(parts: Draft) -> None:
    k1 = design(parts, location="C1").device("K1", "TEST-RLY-2CO")
    with pytest.raises(AuthorError, match=r"not looked up by a string, 'A1': write \.A1"):
        _ = k1.coil["A1"]
    with pytest.raises(AuthorError, match=r"not looked up by a string, '13': write \[13\]"):
        _ = k1.coil["13"]
    with pytest.raises(AuthorError, match=r"not looked up by a string, '\+': write getattr\(fn, '\+'\)"):
        _ = k1.coil["+"]
    assert k1.coil.A1.name == "A1"


def test_an_engine_function_and_item_refuse_a_string_pin(parts: Draft) -> None:
    item = design(parts, location="C1").device("K1", "TEST-RLY-2CO")._item
    port = item.functions[0].ports[0]
    with pytest.raises(AuthorError, match="not looked up by a string"):
        _ = item.functions[0][port.name]
    with pytest.raises(AuthorError, match="not looked up by a string"):
        _ = item[port.name]


@pytest.mark.parametrize(
    ("spelling", "error", "fix"),
    [
        (lambda k1: k1[13], AuthorError, "K1.no_1[13]"),
        (lambda k1: k1["13"], AuthorError, "K1.no_1[13]"),
        (lambda k1: k1["A1"], AuthorError, "K1.coil.A1"),
        (lambda k1: k1.A1, AuthorAttributeError, "K1.coil.A1"),
        (lambda k1: getattr(k1, "A1"), AuthorAttributeError, "K1.coil.A1"),  # noqa: B009 -- the spelling under test
    ],
)
def test_a_device_with_a_part_has_no_pins_and_names_the_functions_spelling(parts: Draft, spelling, error, fix) -> None:
    k1 = design(parts, location="C1").device("K1", "TEST-RLY-2CO")
    with pytest.raises(error) as raised:
        spelling(k1)
    assert str(raised.value) == f"K1 has no pins of its own: write {fix}"
    assert not hasattr(k1, "A1")


def _box(parts: Draft):
    d = design(parts, location="C1")
    return d.device("E1", None, external=True, terminals=("U", "1", "24V+", "+"))


@pytest.mark.parametrize(
    ("marking", "fix"),
    [("U", "E1.U"), ("1", "E1[1]"), ("24V+", "E1.P_24V_plus"), ("+", "getattr(E1, '+')")],
)
def test_a_box_refuses_a_string_index_and_names_the_typed_spelling(parts: Draft, marking: str, fix: str) -> None:
    e1 = _box(parts)
    with pytest.raises(AuthorError) as raised:
        _ = e1[marking]
    assert str(raised.value) == f"a pin is not looked up by a string, {marking!r}: write {fix}"


def test_a_box_keeps_its_attribute_and_integer_pins(parts: Draft) -> None:
    e1 = _box(parts)
    assert e1.P_24V_plus.name == "24V+"
    assert e1.P_24V_plus is getattr(e1, "24V+")  # raw getattr resolves; not taught (R6448)
    assert (e1.U.name, e1[1].name, getattr(e1, "+").name) == ("U", "1", "+")


@pytest.mark.parametrize("name", ["box", "Z"])
def test_a_box_has_no_function_to_name_and_lists_its_pins(parts: Draft, name: str) -> None:
    with pytest.raises(AuthorAttributeError) as raised:
        getattr(_box(parts), name)
    assert str(raised.value).startswith(f"E1 has no function or pin {name!r}; pins: ")
    for spelling in ("E1.U", "E1[1]", "E1.P_24V_plus", "getattr(E1, '+')"):
        assert spelling in str(raised.value)


def test_no_device_lookup_takes_a_string_in_its_signature() -> None:
    """`Device[...]` and `BoxDevice[...]` annotate `int`: a type parameter would hide a `str` bound."""
    found = [
        ast.unparse(node.args.args[1].annotation or ast.Name("object"))
        for path in ("surface/_device.py", "surface/_box_device.py")
        for node in ast.walk(ast.parse((SOURCE / path).read_text()))
        if isinstance(node, ast.FunctionDef) and node.name == "__getitem__"
    ]
    assert found == ["int", "int"]


def test_no_pin_lookup_takes_a_string_in_its_signature() -> None:
    """The engine and surface lookups name `int`, not `str`, for the marking."""
    trees = [ast.parse((SOURCE / path).read_text()) for path in ("handles.py", "surface/_handles.py")]
    found = [
        ast.unparse(node.args.args[1].annotation or ast.Name("object"))
        for tree in trees
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name in {"__getitem__", "_pin_item"}
    ]
    assert len(found) == 2
    assert all("str" not in annotation for annotation in found), found
