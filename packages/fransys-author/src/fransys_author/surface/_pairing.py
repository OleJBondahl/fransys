"""The pole rule and the pairing of series ends, pure functions over the part's facts."""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, NamedTuple, cast

from fransys_author.errors import AuthorError
from fransys_model.derive import Pole, poles_of_template
from fransys_model.elecdef import ConductorMark, TerminalRole
from fransys_model.vocab import (
    FunctionTemplate,
    InternalLink,
    PlcChannelFacet,
    PlcRequestFacet,
    TerminalTemplate,
)
from fransys_model.vocab import Terminal as ModelTerminal

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from fransys_author.handles import Fn, Terminal
    from fransys_author.surface._ledger import Ledger
    from fransys_model.kernel import Draft, Id
    from fransys_model.vocab import Function

_PHASE = tuple(ConductorMark)
NO_SIDE_FIX = (
    "its part states no line side. The part's author adds the port key `side` in the part file; "
    "otherwise wire its pins with fr.series(pin, pin, wire=...)"
)
PARTLESS_FIX = (
    "{what} belongs to a device with no part, so this call cannot read its poles. A series takes "
    "such a device only as its last element: make it the last element, or wire it per core "
    "with fr.series(pin, pin, wire=...)"
)
_BY_HAND = "wire the poles one by one with fr.series(pin, pin, wire=...)"


def label_of(el: object) -> str:
    """The printed name of a series element, for a message: `Q1`, `K1.coil`, `X1`, `230V`."""
    fn = getattr(el, "_fn", None)
    label = getattr(el, "_label", None) or getattr(el, "_tag", None) or getattr(el, "_name", None)
    if fn is not None and label:
        return f"{label}.{fn.name}"
    return str(label or (f"({', '.join(map(label_of, el))})" if isinstance(el, tuple) else getattr(el, "name", type(el).__name__)))


class End(NamedTuple):
    """One end of a series element: a port and its conductor mark, `None` when unstated.

    Does not read a marking or a name: the mark is the part's `conductor_mark` fact.
    """

    port: Terminal
    mark: ConductorMark | None


class Ends(NamedTuple):
    """The line ends, the load ends and the optional PE port of one series element.

    Does not pair anything: `pair` joins one element's load ends to the next one's line ends.
    """

    line: tuple[End, ...]
    load: tuple[End, ...]
    pe: Terminal | None = None


class SeriesPart:
    """What every handle in a series shares: no width of its own, and a plain entry side.

    Does not take a `Design` it does not need: `design` is the one the series is written in.
    """

    _enters_from_field = False

    def _series_width(self) -> int | None:
        return None


class SeriesElement(SeriesPart, ABC):
    """A handle that stands in a series; `Device`, `Fn` and `Pin` are dispatched apart."""

    @abstractmethod
    def _series_ends(self, design: Ledger, width: int | None) -> Ends: ...


class SeriesBridge(SeriesPart, ABC):
    """A cable-like element that lands between its two neighbours instead of being wired to them.

    Does not get wired by the series: it is handed each neighbour and its ends.
    """

    @abstractmethod
    def _series_between(self, design: Ledger, before: tuple[object, Ends], after: tuple[object, Ends], series: str) -> None: ...


class PartFacts:
    """The part library's port templates, function templates and links, indexed once.

    Does not copy the design: it asks the design draft for each handle's template.
    """

    def __init__(self, library: Draft, design: Draft) -> None:
        """Index `library`; `design` is the engine draft the handles' records live in."""
        self._design = design
        self.templates: dict[Id[TerminalTemplate], TerminalTemplate] = {}
        self._functions: dict[Id[FunctionTemplate], FunctionTemplate] = {}
        self._channels: dict[Id[FunctionTemplate], PlcChannelFacet] = {}
        for record in library.records():
            if isinstance(record, TerminalTemplate):
                self.templates[record.id] = record
            elif isinstance(record, FunctionTemplate):
                self._functions[record.id] = record
            elif isinstance(record, PlcChannelFacet):
                self._channels[record.subject] = record
        self._links: dict[Id[FunctionTemplate], list[InternalLink]] = {}
        for record in library.records():
            if isinstance(record, InternalLink):
                owner = self.templates[record.a].function
                self._links.setdefault(owner, []).append(record)

    def port_template(self, port: Terminal) -> TerminalTemplate:
        """The template of the engine `port`.

        Raises `AuthorError` for a port made without a part: it has no template.
        """
        record = cast("ModelTerminal", self._design.record_of(port.id))
        if record.template is None:
            raise AuthorError(PARTLESS_FIX.format(what=f"pin {port.name!r}"))
        return self.templates[record.template]

    def function_template(self, fn: Fn) -> FunctionTemplate:
        """The template of the engine function `fn`.

        Raises `AuthorError` for a function made without a part: it has no template.
        """
        record = cast("Function", self._design.record_of(fn.id))
        if record.template is None:
            raise AuthorError(PARTLESS_FIX.format(what=f"function {fn.name!r}"))
        return self._functions[record.template]

    def partless(self, fn: Fn) -> bool:
        """Whether `fn` belongs to a device made without a part (`template` is `None`)."""
        return cast("Function", self._design.record_of(fn.id)).template is None

    def protective(self, port: Terminal) -> bool:
        """Whether the engine `port` is a pin of a function whose part states a protection type.

        A fuse or breaker part states one; a port made without a part is not protective.
        """
        record = cast("ModelTerminal", self._design.record_of(port.id))
        if record.template is None:
            return False
        function = self.templates[record.template].function
        return self._functions[function].protection_type is not None

    def channel(self, fn: Fn) -> PlcChannelFacet | None:
        """The `plc_channel` fact of the function `fn`, `None` when it is no PLC channel.

        A function made without a part has no template and is no channel.
        """
        record = cast("Function", self._design.record_of(fn.id))
        return self._channels.get(cast("Id[FunctionTemplate]", record.template))

    def requests(self) -> dict[Id[Function], PlcRequestFacet]:
        """The PLC request of each function that has one, as the design stands now.

        Does not cache: a request made after the last call counts.
        """
        found = (r for r in self._design.records() if isinstance(r, PlcRequestFacet))
        return {r.subject: r for r in found}

    def links(self, fn: Fn) -> list[InternalLink]:
        """The internal links of the function `fn`, in no order.

        Does not decide which link is a pole: `function_poles` does.
        """
        return self._links.get(self.function_template(fn).id, [])

    def mark(self, port: Terminal) -> ConductorMark | None:
        """The conductor mark of `port`, `None` when the part does not state one.

        Does not infer a mark from the pin's name or marking.
        """
        if cast("ModelTerminal", self._design.record_of(port.id)).template is None:
            return None
        return self.port_template(port).conductor_mark


def _need_sides(fn: Fn, found: tuple[Pole, ...]) -> None:
    """Raise when a two-pin pole has no line side; its pins are named in the message only."""
    for pole in found:
        if pole.line is None and pole.ends[0] != pole.ends[1]:
            a, b = pole.ends
            msg = f"{fn.name!r} pole {a.name}/{b.name} has no line side: {NO_SIDE_FIX}"
            raise AuthorError(msg)


def _phase(end: End) -> int:
    return _PHASE.index(cast("ConductorMark", end.mark))


def template_poles(facts: PartFacts, fn: Fn) -> tuple[Pole, ...]:
    """The part's poles of `fn`: `poles_of_template`, sideless: no stated side, no poles."""
    ports = {facts.port_template(port).id for port in fn.ports}
    templates = (facts.templates[i] for i in ports)
    return poles_of_template(facts.function_template(fn).kind, templates, facts.links(fn), sideless=True)


def split_pe(ports: Iterable[Terminal], owner: str) -> tuple[tuple[Terminal, ...], Terminal | None]:
    """`ports` without the PE-role ones, and the one PE-role port, the protective end of `owner`."""
    ports = tuple(ports)
    kept = tuple(p for p in ports if p.pin_role is not TerminalRole.PE)
    pe = tuple(p for p in ports if p not in kept)
    if len(pe) > 1:
        msg = (
            f"{owner} has {len(pe)} PE pins ({', '.join(p.name for p in pe)}) on one side: "
            "pair one PE end; wire the other with fr.earth or a strip bridge"
        )
        raise AuthorError(msg)
    return kept, next(iter(pe), None)


def poles(facts: PartFacts, fn: Fn, *, partless_ok: bool = False) -> list[tuple[Terminal, Terminal]]:
    """The poles of `fn` as (line port, load port), in the model's pole order.

    Does not read a name or guess a side: `poles_of_template` does. `partless_ok`: pins are poles.
    """
    if partless_ok and facts.partless(fn):
        return [(port, port) for port in split_pe(fn.ports, fn.name)[0]]
    found = template_poles(facts, fn)
    _need_sides(fn, found)
    by_template = {facts.port_template(port).id: port for port in fn.ports}
    return [(by_template[pole.ends[0].id], by_template[pole.ends[1].id]) for pole in found]


def ends_of(facts: PartFacts, fn: Fn, *, partless_ok: bool = False) -> Ends:
    """The line ends, load ends and PE port of `fn`, one pair per pole of `poles`.

    Does not pair them with another element's ends: `pair` does.
    """
    pairs = poles(facts, fn, partless_ok=partless_ok)
    pe = split_pe(fn.ports, fn.name)[1]
    line = tuple(End(a, facts.mark(a)) for a, _ in pairs)
    load = tuple(End(b, facts.mark(b)) for _, b in pairs)
    return Ends(line, load, pe)


def _by_mark(source: Sequence[End], load: Sequence[End], names: tuple[str, str]) -> list[tuple[Terminal, Terminal]]:
    first, second = sorted(source, key=_phase), sorted(load, key=_phase)
    a, b = [_PHASE[_phase(e)].marking for e in first], [_PHASE[_phase(e)].marking for e in second]
    if a != b:
        msg = f"{names[0]} carries {', '.join(a)} where {names[1]} takes {', '.join(b)}: conductors pair by name, so {_BY_HAND}"
        raise AuthorError(msg)
    return [(x.port, y.port) for x, y in zip(first, second, strict=True)]


def _ends_text(ends: Sequence[End]) -> str:
    """`2 poles (L1, N)`: the count, then each end's conductor or pin."""
    named = ", ".join(e.mark.marking if e.mark is not None else e.port.name for e in ends)
    return f"{len(ends)} pole{'' if len(ends) == 1 else 's'} ({named})"


def pair(source: Sequence[End], load: Sequence[End], names: tuple[str, str] = ("the source", "the load")) -> list[tuple[Terminal, Terminal]]:
    """Pair `source` ends with `load` ends: by conductor mark when all have one, else by position.

    Does not pair unequal counts: the message names both elements, their poles and the call.
    """
    if (n := len(source)) != (m := len(load)):
        fix = f"give {names[1]} one pin for this connector, or use a part that models its {m} contacts" if n == 1 else _BY_HAND
        fix = f"use a function of {n} poles there, or {fix}" if m == 1 else fix
        msg = f"{names[0]} leaves with {_ends_text(source)} but {names[1]} takes {_ends_text(load)}: {fix}"
        raise AuthorError(msg)
    if same := next((a.port for a, b in zip(source, load, strict=True) if a.port.id == b.port.id), None):
        msg = f"{names[0]} and {names[1]} are joined at the same pin {same.name}: a wire joins two different pins, so name another pin"
        raise AuthorError(msg)
    for side, name in ((source, names[0]), (load, names[1])):
        if (bare := [e.port.name for e in side if e.mark is None]) and len(bare) < len(side):
            msg = f"{name} has pins with no conductor mark ({', '.join(bare)}) beside marked ones: name the pins, {_BY_HAND}"
            raise AuthorError(msg)
    ends = (*source, *load)
    if ends and all(end.mark is not None for end in ends):
        return _by_mark(source, load, names)
    return [(a.port, b.port) for a, b in zip(source, load, strict=True)]
