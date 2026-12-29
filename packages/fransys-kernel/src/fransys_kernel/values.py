"""Kernel values: the closed leaf-type set a record may hold (kernel-records.md, decision 0006)."""

import dataclasses
from decimal import Decimal
from enum import Enum
from types import NoneType
from typing import TYPE_CHECKING, Any, ClassVar, Protocol, cast, get_args, get_type_hints

import elecdef
import refdef
from elecdef import connector, plc, supply, terminal_block, terminals, vocab

from .errors import ValueTypeError
from .ids import Id
from .registry import (
    is_enum_by_name,
    is_registered_enum,
    is_value_class,
    register_value_alias,
    register_value_class,
)
from .schema import cached_field_info

if TYPE_CHECKING:
    from collections.abc import Mapping

    from _typeshed import DataclassInstance

    from .schema import FieldInfo


class ValueRecord(Protocol):
    """Structural stand-in for an instance of a `@value`-decorated class.

    Any frozen, slotted dataclass without identity qualifies; no explicit inheritance
    is required.
    """

    __dataclass_fields__: ClassVar[Mapping[str, Any]]


type Value = str | int | bool | Decimal | Enum | Id[Any] | tuple[Value, ...] | frozendict[str, Value] | ValueRecord | None
register_value_alias(Value)

# Exact types only: a `str` or `int` subclass could carry mutable state of its own.
_LEAF_TYPES = frozenset({str, int, bool, NoneType})

# Canonical JSON writes and reads every value as text, and a huge one would not survive it:
# CPython refuses to turn an int of more than 640 digits (its smallest configurable limit)
# into text, and `format(Decimal, "f")` spells out an exponent digit by digit.
_MAX_INT_BITS = 2048  # 617 digits
MAX_EXPONENT = 1000

# The family libraries' value classes (decision model-0370). Every class and enum named in a
# door's `__all__` is registered here, once: enums are stored by member name, as `Unit` has tuple
# values, and the tag is the door and the name, so `elecdef.Issue` and `refdef.Issue` differ.
_FAMILY_DOORS = (elecdef, vocab, connector, terminals, terminal_block, plc, supply, refdef)


def register_enum[E: Enum](cls: type[E]) -> type[E]:
    """Mark `cls` as an allowed `Value` leaf.

    `check_value` rejects any `Enum` subclass that was never passed through this
    decorator.
    """
    register_value_class(cls)
    return cls


def _register(found: object, tag: str | None = None) -> None:
    """Register a library enum or dataclass and, from its fields, the ones its door omits.

    Stored: an enum by member name, a dataclass by field and rebuilt by its constructor, `At` by its items, `Ranges` and a frozenset
    (in canonical order) as lists, a union or base-class slot with its class tag. `SCHEMA_VERSION` moves with any change of this.
    """
    for arg in get_args(found):
        _register(arg)
    if not isinstance(found, type) or is_value_class(found) or is_registered_enum(found):
        return
    if (tag and issubclass(found, Enum)) or dataclasses.is_dataclass(found):
        register_value_class(found, tag, by_name=issubclass(found, Enum))
        for hint in get_type_hints(found).values():
            _register(hint)


for _door in _FAMILY_DOORS:
    for _name in _door.__all__:
        _register(getattr(_door, _name), f"{_door.__name__}.{_name}")


def check_value(value: object, specs: dict[type, FieldInfo], *, path: tuple[str, ...] = ()) -> None:
    """Raise `ValueTypeError` for anything outside the closed set in design/kernel-records.md 5.1.

    `path` names where `value` sits in the containing structure; a `@record` may not be nested.
    `specs` is the caller's one `{class: FieldInfo}` memo, so each `@value` class resolves once.
    """
    kind = type(value)
    if kind is int:
        _check_int(cast("int", value), path)
    elif kind in _LEAF_TYPES:
        return
    elif kind is Decimal:
        _check_decimal(cast("Decimal", value), path)
    elif isinstance(value, Enum):
        _check_enum(value, path)
    else:
        _check_container(value, specs, path)


def _check_container(value: object, specs: dict[type, FieldInfo], path: tuple[str, ...]) -> None:
    kind = type(value)
    if kind in (tuple, frozenset):  # a frozenset has no order: its index only names the item
        for index, item in enumerate(cast("tuple[object, ...]", value)):
            check_value(item, specs, path=(*path, str(index)))
    elif kind is frozendict:
        _check_frozendict(cast("frozendict[Any, Any]", value), specs, path)
    elif is_value_class(kind):
        _check_value_record(cast("DataclassInstance", value), specs, path)
    else:
        raise _reject(path, f"{kind.__name__} is not an allowed value type")


def _check_int(number: int, path: tuple[str, ...]) -> None:
    if number.bit_length() > _MAX_INT_BITS:
        raise _reject(path, f"int of {number.bit_length()} bits is over the {_MAX_INT_BITS}-bit limit")


def _check_decimal(number: Decimal, path: tuple[str, ...]) -> None:
    # NaN != NaN and sNaN raises on compare and hash, so neither can be a quantity.
    if not number.is_finite():
        raise _reject(path, f"Decimal {number} is not finite")
    if abs(number.adjusted()) > MAX_EXPONENT:
        raise _reject(path, f"Decimal {number} has an exponent beyond {MAX_EXPONENT}")


def _check_enum(member: Enum, path: tuple[str, ...]) -> None:
    if not is_registered_enum(type(member)):
        raise _reject(path, f"enum {type(member).__name__} is not registered with register_enum")
    if not is_enum_by_name(type(member)):  # by name, any member value will do
        # Enums serialise by value, so a float or tuple member would smuggle itself in.
        if type(member.value) not in (str, int):
            raise _reject(path, f"enum member {member} has a {type(member.value).__name__} value")
        if type(member.value) is int:
            _check_int(member.value, path)


def _check_frozendict(mapping: frozendict[Any, Any], specs: dict[type, FieldInfo], path: tuple[str, ...]) -> None:
    for key, item in mapping.items():
        if type(key) is not str:
            raise _reject(path, f"a frozendict key is a {type(key).__name__}, not a str")
        check_value(item, specs, path=(*path, key))


def _check_value_record(instance: DataclassInstance, specs: dict[type, FieldInfo], path: tuple[str, ...]) -> None:
    # `@value` makes the class frozen and slotted, so only its fields can hold something bad.
    for field in cached_field_info(type(instance), specs).fields:
        check_value(getattr(instance, field.name), specs, path=(*path, field.name))


def _reject(path: tuple[str, ...], why: str) -> ValueTypeError:
    where = ".".join(path) or "<top level>"
    return ValueTypeError(f"{where}: {why}", path=path)
