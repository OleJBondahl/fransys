"""The text of an off stub and of a leaving line's stub (decision model-0032)."""

lazy from collections.abc import Iterable, Sequence

from fransys_model.derive.designation import (
    printed_designation,
)
from fransys_model.derive.document_sets import set_context
from fransys_model.derive.facts.house_settings import stub_text_of
from fransys_model.derive.line_fact import ends_whole_line
from fransys_model.derive.location_text import stub_far_end
from fransys_model.layout import (
    DrawingSet,
    LinkMarker,
    Page,
    Side,
    StubText,
    layout_of,
)
lazy from fransys_model.kernel import Id, Model, ModelError
lazy from fransys_model.vocab.core import Item, Terminal, Unit

lazy from .stands import drawn_stands
lazy from .stub_far import stub_far


def off_stub_line(form: StubText, cable: str, *, north: bool, far: str, ports: Iterable[str]) -> str:
    """One off stub's text, `-W3 → +EXT-M1:U1 U2`: what layout measures and derive prints.

    `cable` is the carrier's `-designation` (empty for none), `far` the far device's product
    designation and `ports` the far end's port tails, each with or without its leading `:`,
    listed in the order given. The arrow points up (`form.arrow_in`) for a stub facing north,
    else `form.arrow_out`; `form` is the `[stub]` record.
    """
    arrow = form.arrow_in if north else form.arrow_out
    tails = form.port_join.join(port.removeprefix(":") for port in ports if port)
    joined = f"{far}{form.port_sep}{tails}" if tails else far
    return " ".join(part for part in (cable, arrow, joined) if part)


def where_line(model: Model, page: Id[Page] | None, ports: Sequence[Id[Terminal]], position: str) -> str:
    """A where-text's line: `position`, behind each cable landing on one of the symbol's `ports` that stands a power symbol.

    `page` is the reading page, `None` before the pages exist (the room a line takes); an empty `position` leaves the cables alone.
    """
    stood = drawn_stands(model)
    near = [port for port in ports if port in stood]
    unit = None if page is None else set_context(layout_of(model, DrawingSet)[layout_of(model, Page)[page].drawing_set])
    cables = (printed_designation(model, c, unit=unit) for *_, c in (stub_far(model, near) if near else ()) if c is not None)
    return " ".join(filter(None, (*dict.fromkeys(cables), position)))


def line_stub_line(form: StubText, line: str, *, north: bool, far: Sequence[tuple[str, str]]) -> str:
    """A leaving line's single stub, `-W3 → +EXT-M1 p2:4A, +EXT-M2 p2:5C`: line, arrow, far devices.

    `far` is each far device with where it is drawn in the stub's drawing set, `position_text`'s
    form, or "" for none. No place at all keeps the first device alone, the text without places.
    The arrow is `form`'s: up for a stub facing north, else the other.
    """
    listed = far if any(place for _, place in far) else far[:1]
    devices = ", ".join(f"{device} {place}" if place else device for device, place in listed)
    return off_stub_line(form, line, north=north, far=devices, ports=())


def _cable_and_head(model: Model, unit: Id[Unit] | None, carrier: Id[Item] | None, far: Id[Terminal], port: Id[Terminal]) -> tuple[str, str, str]:
    """The printed carrier (`""` for none), the far device and the far port's tail in `unit`."""
    cable = "" if carrier is None else printed_designation(model, carrier, unit=unit)
    head, tail = stub_far_end(model, far, port, unit=unit)
    return cable, head, tail


def stub_text_at(
    model: Model,
    unit: Id[Unit] | None,
    ends: tuple[Id[Terminal], Id[Terminal], Id[Item] | None],
    *,
    north: bool,
    whole: bool,
) -> str:
    """One conductor end's line of a stub: `ends` is `stub_far`'s `(near, far, carrier)`.

    `whole` says the stub ends every conductor of its carrier's line, so it names no port.
    """
    port, far, carrier = ends
    cable, head, tail = _cable_and_head(model, unit, carrier, far, port)
    form = stub_text_of(model)
    if whole:
        return line_stub_line(form, cable, north=north, far=[(head, "")])
    return off_stub_line(form, cable, north=north, far=head, ports=(tail,))


def stub_texts(
    model: Model,
    unit: Id[Unit] | None,
    ends: Sequence[tuple[Id[Terminal], Id[Terminal], Id[Item] | None]],
    *,
    north: bool,
    places: Sequence[str] = (),
) -> tuple[str, ...]:
    """The lines one off stub ending `ends` prints, one each; layout sizes its box from them.

    `places` is each end's drawn place, `position_at`'s text, in `ends`' order: the placed form ends each line with its place.
    None gives the text without places.

    A stub ending every conductor of a line prints `-W14 → -M1`; one ending fewer names each far port.
    Equal lines print once: two ends that differ only in the near port read the same.
    """
    carriers = [carrier for _, _, carrier in ends]
    lines = [stub_text_at(model, unit, end, north=north, whole=end[2] is not None and ends_whole_line(model, end[2], carriers)) for end in ends]
    placed = zip(lines, places or [""] * len(lines), strict=True)
    return tuple(dict.fromkeys(f"{line} {place}" if place else line for line, place in placed))


def off_stub_text(model: Model, marker: LinkMarker) -> tuple[str, ...]:
    """What an off stub says, the lines for the conductors it ends, one each: `-W3 → +EXT-M1:U1 U2`: cable, arrow, far device and its ports.

    `stub_texts` of the marker's pairs; render prints it; `←` faces `Side.N`, else `→`. Raises `ModelError` without `far`.
    """
    if not marker.pairs:
        msg = "off_stub_text needs a marker with a far port: an off stub, or a tag naming far pins out of the set"
        raise ModelError(msg)
    unit = set_context(layout_of(model, DrawingSet)[layout_of(model, Page)[marker.page].drawing_set])
    north = marker.facing is Side.N
    return stub_texts(model, unit, [(pair.port, pair.far, pair.carrier) for pair in marker.pairs], north=north)
