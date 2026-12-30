"""Surface handles over the engine's: `Fn` and `Terminal`, with every pin access checked at the line."""

from typing import Any, Literal, overload
lazy from collections.abc import Sequence
lazy from decimal import Decimal

from fransys_author.errors import AuthorAttributeError, AuthorError
lazy from fransys_author.design import Scope
lazy from fransys_author.handles import Fn as EngineFn
lazy from fransys_author.handles import Terminal, attribute_pin, refuse_string_pin
lazy from fransys_author.surface import _fn_pole, _throws
lazy from fransys_author.surface._removed import refuse
lazy from fransys_model.derive.order import pin_rungs
lazy from fransys_model.elecdef import Signal, Unit
lazy from fransys_model.kernel import Id, natural_join
lazy from fransys_model.vocab import Function as ModelFunction


def pick(
    owner: str,
    name: str,
    found: Sequence[tuple[str, Terminal]],
    error: type[AuthorError] = AuthorError,
) -> Terminal:
    """The pin named `name` among `found` (function name, pin); none raises `error`."""
    for _, pin in found:
        if pin.name == name:
            return pin
    names = natural_join({pin.name for _, pin in found}) or "none"
    msg = f"{owner} has no pin {name!r}; pins: {names}"
    raise error(msg)


def fn_label(fn: Fn) -> str:
    """The text a message names a function by: `K1.coil`."""
    return f"{fn._label}.{fn._fn.name}"


class Fn[P: int = Any]:
    """One function of a device: `K1.coil`; a pin by `[ ]` (`Q1.main[2]`) or by name (`K1.coil.A1`).

    `P` is the pin numbers it accepts: any by default, none on `TypedFn`, so a generated part's stub names them.

    Does not accept a guessed name: an unknown pin raises and lists the pins it has.
    """

    def __init__(self, label: str, fn: EngineFn, scope: Scope | None = None) -> None:
        """Wrap the engine function `fn` of device `label`, made in `scope`; `Device` builds it."""
        self._label, self._fn, self._scope = label, fn, scope

    @property
    def id(self) -> Id[ModelFunction]:
        """The model id of the function, as a page's `data-function` value names it.

        Does not change between the draft and the built model.
        """
        return self._fn.id

    @property
    def terminals(self) -> tuple[Terminal, ...]:
        """The function's pins in the connector list's order: `1, 2, 10, A1`.

        Does not follow the part file's order. `a.terminals[i]` is the i-th pin, counted from 0.
        """
        return tuple(sorted(self._fn.ports, key=lambda pin: pin_rungs(pin.name, pin.key)))

    def _pins(self) -> list[tuple[str, Terminal]]:
        return [(self._fn.name, pin) for pin in self._fn.ports]

    def __getitem__(self, m: P) -> Terminal:
        """The pin marked `m`, an integer: `K1.coil[2]`; a named pin is an attribute (`K1.coil.A1`).

        Does not accept a string, and does not guess: an unknown marking raises and lists the pins.
        """
        if isinstance(m, str):
            refuse_string_pin(m)
        return pick(f"{self._label}.{self._fn.name}", str(m), self._pins())

    @overload
    def __getattr__(self, name: Literal["make", "brk"]) -> _throws.Throw: ...
    @overload
    def __getattr__(self, name: P) -> Terminal: ...
    def __getattr__(self, name: str) -> Terminal | _throws.Throw:
        """The pin named `name` (`K1.coil.A1`); a changeover's throw `make` or `brk`.

        Does not guess: an unknown name raises an `AttributeError` that lists the pins.
        """
        if name.startswith("__") or "_fn" not in vars(self):  # copy, unpickle: no recursion
            raise AuthorAttributeError(name)
        if name == "limits":
            refuse("Fn", name)
        if name in _throws.THROWS and not any(pin.name == name for pin in self._fn.ports):
            return _throws.throw(self._label, self._fn, name)
        owner, pins = f"{self._label}.{self._fn.name}", self._pins()
        return pick(owner, attribute_pin(name, pins), pins, AuthorAttributeError)

    def pole(self, n: int, /) -> _fn_pole.FnPole:
        """Core: one pole of this function as a series element, counted from 1 in pole order.

        Example: `fr.series(s1.main.pole(2), f2.element, wire=1.5)`; the series is one pole wide.

        Does not accept a changeover (use .make or .brk) or a pole past the function's count.
        """
        return _fn_pole.checked(self, n)

    def plc(
        self,
        signal: Signal | None = None,
        name: str | None = None,
        *,
        routing: str | None = None,
        configured: bool = True,
        description: str | None = None,
    ) -> Fn:
        """Core: request a PLC channel of kind `signal` (`DI`, `DO`, `AI`, `AO`) named `name`, or set a module channel's own settings.

        Does not pick a channel: the allocation pass binds the request later. On a module's channel
        handle (`module.ai_1.plc(name="unused")`) give no `signal`: `name`, `routing` (a CDP path,
        `""` writes it empty) and `configured=False` (leave the channel out of the CDP file) apply to it.
        `description` is one line of text for the PLC list; a blank one raises.
        """
        self._fn.plc(signal, name, routing=routing, configured=configured, description=description)
        return self

    def scale(self, unit: Unit | None = None, *, raw: tuple[int, int], eng: tuple[str | Decimal, str | Decimal]) -> Fn:
        """Core: scale the raw signal range `raw` to the engineering range `eng` in `unit`.

        Does not round: a float in `eng` is read through `str`. `unit=None` writes no unit
        and a string raises. On a spare analogue channel's handle it scales that channel.
        """
        self._fn.scale(unit, raw=raw, eng=eng)
        return self
