"""A pin is looked up by an integer or an attribute; `Fn[...]` and `Item[...]` refuse a string (API-AUTHOR-A)."""

import ast
from pathlib import Path

import pytest
from fransys_author import AuthorError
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
