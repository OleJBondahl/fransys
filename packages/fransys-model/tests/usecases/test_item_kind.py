"""`item_kind` and `signal_kind` (model-0197) over the two synthetic designs merged."""

from cabinet import build_cabinet
from harness_board import build_harness_board

from fransys_model.derive import ItemKind, SignalKind, item_kind, printed_designation, signal_kind
from fransys_model.derive.facts.item_predicates import is_cable
from fransys_model.derive.facts.plc_wiring import is_digital_out
from fransys_model.elecdef import Signal
from fransys_model.kernel import Model, freeze, merge
from fransys_model.vocab.facets.plc import PlcBindingFacet, PlcChannelFacet, PlcRequestFacet
from fransys_model.vocab.tables import facets_of, functions, items


def _model() -> Model:
    return freeze(merge(build_cabinet(), build_harness_board()))


def _kinds() -> dict[str, set[ItemKind]]:
    """The kinds of the items that print each designation; an untagged cable is left out."""
    model = _model()
    found: dict[str, set[ItemKind]] = {}
    for item, record in items(model).items():
        if record.tag is None and is_cable(model, item):
            continue  # the untagged harness cable prints nothing until the numbering pass
        found.setdefault(printed_designation(model, item), set()).add(item_kind(model, item))
    return found


def test_each_designation_reads_its_own_kind() -> None:
    """A strip, a cable, a harness, its plug, a board, a PLC module and a plain device."""
    kinds = _kinds()
    assert kinds["-X1"] == {ItemKind.STRIP}
    assert kinds["-W1"] == {ItemKind.CABLE}
    assert kinds["-WH1"] == {ItemKind.HARNESS}
    assert kinds["-WH1-H1"] == {ItemKind.CONNECTOR}
    assert kinds["-A2"] == {ItemKind.BOARD}
    assert kinds["-A11"] == {ItemKind.PLC_MODULE}
    assert kinds["-K1"] == {ItemKind.DEVICE}


def test_every_kind_is_reached_and_a_terminal_is_a_terminal() -> None:
    """Every kind but the tag-less junction (`test_junction.py`); a strip's children are terminals."""
    kinds = _kinds()
    assert set().union(*kinds.values()) == set(ItemKind) - {ItemKind.JUNCTION}
    assert {k for name, ks in kinds.items() if ":" in name for k in ks} == {ItemKind.TERMINAL}


def test_signal_kind_maps_every_signal_type() -> None:
    """Each of the eight types has a kind, and the four kinds are all used."""
    got = {signal: signal_kind(signal) for signal in Signal}
    assert got[Signal.DI] is SignalKind.DIGITAL_IN
    assert got[Signal.RELAY] is SignalKind.DIGITAL_OUT
    assert got[Signal.RTD] is SignalKind.ANALOGUE_IN
    assert got[Signal.AO_CURRENT] is SignalKind.ANALOGUE_OUT
    assert set(got.values()) == set(SignalKind)


def test_a_bound_channel_and_the_request_it_serves_give_one_kind() -> None:
    """Reading the channel's facet and the field request's facet agree on every binding."""
    model = _model()
    channel_facets = {f.subject: f for f in facets_of(model, PlcChannelFacet).values()}
    requests = {f.subject: f for f in facets_of(model, PlcRequestFacet).values()}
    bindings = list(facets_of(model, PlcBindingFacet).values())
    assert bindings
    for binding in bindings:
        template = functions(model)[binding.channel].template
        assert template in channel_facets
        channel = channel_facets[template]
        requested = requests[binding.subject].signal
        assert requested is not None
        assert signal_kind(channel.signal) is signal_kind(requested)


def test_the_library_signal_flags_are_the_old_signal_table() -> None:
    """Each `Signal` carries the `(output, analogue)` pair the deleted Fransys table gave, and only DO and RELAY are digital out."""
    old = {
        Signal.DI: (False, False),
        Signal.DO: (True, False),
        Signal.AI_CURRENT: (False, True),
        Signal.AI_VOLTAGE: (False, True),
        Signal.AO_CURRENT: (True, True),
        Signal.AO_VOLTAGE: (True, True),
        Signal.RTD: (False, True),
        Signal.TC: (False, True),
        Signal.RELAY: (True, False),
    }
    assert {s: (s.output, s.analogue) for s in Signal} == old
    assert {s for s in Signal if is_digital_out(s)} == {Signal.DO, Signal.RELAY}
