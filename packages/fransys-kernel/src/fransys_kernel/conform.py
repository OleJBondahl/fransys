"""Conformance: every field of a record matches its annotation (design/kernel-model.md 5.5).

`freeze()` calls `check_record` on each record. The walk checks a value's shape against
its annotation by exact type, so `True` is not an `int` and `1` is not a `Decimal`; then
`check_value` checks that every leaf is legal. Every `Id` met on the way is returned as a
`Reference`, wherever it sits, for `freeze()` to resolve.
"""

import dataclasses
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING, Any, cast

from .errors import ModelError, SchemaError, ValueTypeError
from .registry import is_value_class, slot_tag
from .schema import FieldInfo, Shape, cached_field_info, class_shape, id_type, resolve_target
from .values import check_value

if TYPE_CHECKING:
    from collections.abc import Iterator

    from .ids import Id
    from .record_protocol import Record


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Reference:
    """An `Id` held by a record: where it sits, what it names, what its field declares.

    `path` is dotted from the record's field name (`entries.0.function`). `kind` is the declared
    kind, or `None` for an `Id` under `ext`, `Value` or `Id[Any]`, where only existence is checked.
    """

    path: str
    target: Id[Any]
    kind: str | None


@dataclasses.dataclass(frozen=True, slots=True)
class _Mismatch:
    path: str
    why: str


def check_record(record: Record) -> tuple[tuple[ModelError, ...], tuple[Reference, ...]]:
    """Return the problems with `record`'s fields, and every reference it holds.

    One error per field: `SchemaError` for a mismatched annotation, `ValueTypeError` for a bad one.
    Resolves the class fresh; a caller checking many records shares one memo via `_check_record`.
    """
    return _check_record(record, {})


def _check_record(record: Record, specs: dict[type, FieldInfo]) -> tuple[tuple[ModelError, ...], tuple[Reference, ...]]:
    info = cached_field_info(type(record), specs)
    errors = []
    references = []
    for field in info.fields:
        error, found = _check_field(record, field.name, info.shapes[field.name], specs)
        if error is not None:
            errors.append(error)
        references.extend(found)
    return tuple(errors), tuple(references)


def _check_field(record: Record, name: str, shape: Shape, specs: dict[type, FieldInfo]) -> tuple[ModelError | None, tuple[Reference, ...]]:
    cls = type(record)
    kind = vars(cls)["__kind__"]
    value = getattr(record, name)
    if name == "id":  # the primary key: not a reference; `Draft.add` checks its kind
        if type(value) is not id_type():
            return SchemaError(f"{cls.__qualname__}.id is not an Id", kind=kind), ()
        return _legality(record, name, value, specs), ()
    walked = tuple(_walk(value, shape, name, cls, specs))
    for item in walked:
        if isinstance(item, _Mismatch):
            message = f"{cls.__qualname__}.{item.path}: {item.why}"
            return SchemaError(message, kind=kind, record_id=record.id), ()
    error = _legality(record, name, value, specs)
    if error is not None:
        return error, ()
    return None, tuple(item for item in walked if isinstance(item, Reference))


def _legality(record: Record, name: str, value: object, specs: dict[type, FieldInfo]) -> ValueTypeError | None:
    """Return the `ValueTypeError`, naming `record`, if `value` is not an allowed value."""
    try:
        check_value(value, specs, path=(name,))
    except ValueTypeError as exc:
        return ValueTypeError(str(exc), path=exc.path, record_id=record.id)
    return None


def _walk(value: object, shape: Shape, path: str, owner: type, specs: dict[type, FieldInfo]) -> Iterator[Reference | _Mismatch]:
    if shape.slot and slot_tag(shape.arg, value):  # a slot of several classes walks the value's own
        yield from _walk(value, class_shape(type(value)), path, owner, specs)
    elif shape.form == "union":
        if value is not None:
            yield from _walk(value, cast("Shape", shape.item), path, owner, specs)
    elif shape.form == "seq":
        yield from _walk_seq(value, shape, path, owner, specs)
    elif shape.form == "map":
        yield from _walk_mapping(value, cast("Shape", shape.item), path, owner, specs)
    else:
        yield from _walk_leaf(value, shape, path, owner, specs)


def _walk_leaf(value: object, shape: Shape, path: str, owner: type, specs: dict[type, FieldInfo]) -> Iterator[Reference | _Mismatch]:
    if shape.form == "id":
        yield from _walk_id(value, shape.arg, path, owner)
    elif shape.form == "value":
        yield from _walk_value(value, cast("type", shape.arg), path, owner, specs)
    elif shape.form == "other":  # `Value`, `Id[Any]`, or a name that never resolves at runtime: no shape to check
        yield from _undeclared(value, path)
    elif type(value) is not shape.arg:
        yield _wrong(path, shape.arg, value)


def _walk_seq(value: object, shape: Shape, path: str, owner: type, specs: dict[type, FieldInfo]) -> Iterator[Reference | _Mismatch]:
    if type(value) is not shape.arg:
        yield _wrong(path, shape.arg, value)
        return
    for index, element in enumerate(cast("tuple[object, ...]", value)):
        yield from _walk(element, cast("Shape", shape.item), f"{path}.{index}", owner, specs)


def _walk_mapping(value: object, item: Shape, path: str, owner: type, specs: dict[type, FieldInfo]) -> Iterator[Reference | _Mismatch]:
    if type(value) is not frozendict:
        yield _wrong(path, frozendict, value)
        return
    for key, element in value.items():
        yield from _walk(element, item, _key_path(path, key), owner, specs)


def _walk_id(value: object, target: object, path: str, owner: type) -> Iterator[Reference | _Mismatch]:
    if type(value) is not id_type():
        yield _wrong(path, id_type(), value)
        return
    yield Reference(path=path, target=cast("Id[Any]", value), kind=resolve_target(target, owner, path))


def _walk_value(value: object, value_class: type, path: str, owner: type, specs: dict[type, FieldInfo]) -> Iterator[Reference | _Mismatch]:
    if type(value) is not value_class:
        yield _wrong(path, value_class, value)
        return
    info = cached_field_info(value_class, specs)
    for field in info.fields:
        nested = getattr(value, field.name)
        yield from _walk(nested, info.shapes[field.name], f"{path}.{field.name}", owner, specs)


def _undeclared(value: object, path: str) -> Iterator[Reference | _Mismatch]:
    """Yield every `Id` inside `value`, whose annotation declares no kind for it.

    Also yields a mismatch for a `Decimal`, an enum member or a `@value` instance: written with no
    declared type they come back as a plain string, number or mapping (kernel-model.md 5.6).
    """
    if type(value) is id_type():
        yield Reference(path=path, target=cast("Id[Any]", value), kind=None)
    elif type(value) is tuple:
        for index, item in enumerate(value):
            yield from _undeclared(item, f"{path}.{index}")
    elif type(value) is frozendict:
        for key, item in value.items():
            yield from _undeclared(item, _key_path(path, key))
    elif type(value) is Decimal or isinstance(value, Enum) or is_value_class(type(value)):
        why = (
            f"a {type(value).__name__} cannot be read back where no type is declared "
            "(`Value`, `ext`, or a name imported only for type checking): declare the field"
        )
        yield _Mismatch(path, why)


def _key_path(path: str, key: object) -> str:
    """Extend `path` by a mapping key: dotted if it reads as a name, quoted if not.

    A key containing a dot must not look like a nested field, or two locations would share
    a path and their errors could tie in the sort, which would then follow insertion order.
    """
    if type(key) is not str:  # `check_value` refuses it; never `str()` a key, an int can be huge
        return f"{path}[<{type(key).__name__} key>]"
    return f"{path}.{key}" if key.isidentifier() else f"{path}[{key!r}]"


_HUGE_BITS = 200  # past a point an int refuses to be written
_SHOWN = (str, int, float, bool, type(None))


def _wrong(path: str, expected: object, value: object) -> _Mismatch:
    name = getattr(expected, "__name__", repr(expected))
    got = type(value).__name__
    if type(value) in _SHOWN:  # any other repr may differ from run to run
        huge = isinstance(value, int) and value.bit_length() > _HUGE_BITS
        got += f" {'a huge number' if huge else repr(value)[:60]}"
    return _Mismatch(path, f"expected {name}, got {got}")
