"""A unit's tuple field of devices names every element's boundary by the field, and one element is a valid `parent=` (R5888 Q4)."""

from typing import Any, NamedTuple

import fransys as fr

from fransys_model.refdef import Aspect, level_of
from fransys_model.vocab.tables import boundaries, items

_CONN = "DEMO-CONN-2P"
_LAMP = "DEMO-LAMP-24"


class _Io(NamedTuple):
    X: tuple[Any, Any]
    lamp: Any


@fr.unit("demo-tuple-io", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _io(d: fr.Design) -> _Io:
    first = d.device("X1", _CONN, interface=True)
    second = d.device("X2", _CONN, interface=True)
    lamp = d.device("H1", _LAMP, parent=second)
    return _Io((first, second), lamp)


def _model() -> fr.Model:
    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    d.add(_io, "IO")
    return fr.build(d).model


def test_every_element_of_a_tuple_field_is_named_by_the_field() -> None:
    names = [b.name for b in boundaries(_model()).values()]
    assert names == ["X", "X"]


def test_one_element_is_the_parent_of_an_accessory() -> None:
    model = _model()
    by_tag = {item.tag: item for item in items(model).values()}
    assert by_tag[level_of(Aspect.PRODUCT, "H1")].parent == by_tag[level_of(Aspect.PRODUCT, "X2")].id
