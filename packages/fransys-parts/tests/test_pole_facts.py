"""A port's pole side and conductor mark, from its marking or as stated (parts-0010)."""

from pathlib import Path

import fransys_parts
import pytest
from fransys_parts import PartLibraryError
from part_roots import part_root

from fransys_model.derive import function_templates, port_templates
from fransys_model.elecdef import ConductorMark, Side, TerminalRole
from fransys_model.kernel import freeze
from fransys_model.vocab import TerminalBoundary, TerminalTemplate, WiringRow
from fransys_model.vocab.tables import parts

DEMO = next(p for p in Path(__file__).resolve().parents if (p / "examples").is_dir()) / "examples" / "demo-parts" / "demo_parts"
_HEAD = 'schema = 2\n\n[part]\nmpn = "X-1"\nmanufacturer = "Demo"\ndescription = "d"\ncategory = "generic"\nclass_code = "X"\n'


def _facts(model, name):
    """`(side, conductor_mark)` of the one port template called `name`."""
    (port,) = (p for p in model.tables["port_template"].values() if p.name == name)
    return port.side, port.conductor_mark


def _model(tmp_path, body):
    return freeze(fransys_parts.load_path(part_root(tmp_path, _HEAD + body)))


def _function(kind, ports, links=""):
    return f'\n[[function]]\nname = "f"\nkind = "{kind}"\nports = [{ports}]\n{links}'


def _ports(model, function_kind):
    return {
        p.name: (p.side, p.conductor_mark)
        for p in model.tables["port_template"].values()
        if isinstance(p, TerminalTemplate) and model.tables["function_template"][p.function].kind.value == function_kind
    }


def test_the_demo_contactor_poles_take_side_from_odd_and_even_markings():
    ports = _ports(freeze(fransys_parts.load_path(DEMO)), "contact_make")
    assert ports["1"] == (Side.A, None)
    assert ports["2"] == (Side.B, None)
    assert ports["13"] == (Side.A, None)
    assert ports["14"] == (Side.B, None)


def test_the_demo_coil_a1_is_line_and_a2_is_load():
    ports = _ports(freeze(fransys_parts.load_path(DEMO)), "coil")
    assert ports["A1"][0] is Side.A
    assert ports["A2"][0] is Side.B


def test_the_demo_motor_ends_are_the_three_phases_and_pe_is_the_pe_mark():
    ports = _ports(freeze(fransys_parts.load_path(DEMO)), "actuator")
    assert (ports["U"][1], ports["V"][1], ports["W"][1]) == (
        ConductorMark.L1,
        ConductorMark.L2,
        ConductorMark.L3,
    )
    assert ports["PE"] == (None, ConductorMark.PE)


def test_the_demo_psu_has_n_and_dc_polarity_from_its_markings():
    model = freeze(fransys_parts.load_path(DEMO))
    assert _ports(model, "load")["N"][1] is ConductorMark.N
    supply = _ports(model, "supply")
    assert supply["+"][1] is ConductorMark.L_PLUS
    assert supply["-"][1] is ConductorMark.L_MINUS


def test_the_demo_plc_modules_state_their_supply_pins():
    model = freeze(fransys_parts.load_path(DEMO))
    ports = port_templates(model).values()
    assert {p.conductor_mark for p in ports if p.name == "24V"} == {ConductorMark.L_PLUS}
    assert {p.conductor_mark for p in ports if p.name == "0V"} == {ConductorMark.L_MINUS}


def test_an_even_marking_not_on_a_pole_link_states_nothing(tmp_path):
    model = _model(tmp_path, _function("generic", '{ name = "2", role = "generic" }'))
    assert _facts(model, "2") == (None, None)


def test_a_protective_link_pole_takes_side_from_its_markings(tmp_path):
    ports = '{ name = "1", role = "generic" }, { name = "2", role = "generic" }'
    links = 'links = [{ a = "1", b = "2", kind = "protective" }]'
    model = _model(tmp_path, _function("protection", ports, links))
    assert _facts(model, "1")[0] is Side.A
    assert _facts(model, "2")[0] is Side.B


def test_a_stated_value_wins_over_the_marking(tmp_path):
    ports = '{ name = "1", role = "generic", side = "load", conductor = "N" }, { name = "2", role = "generic", side = "line" }'
    links = 'links = [{ a = "1", b = "2", kind = "switched", rest = "open" }]'
    model = _model(tmp_path, _function("switch", ports, links))
    assert _facts(model, "1") == (Side.B, ConductorMark.N)
    assert _facts(model, "2")[0] is Side.A


def test_a_stated_conductor_wins_over_the_name(tmp_path):
    ports = '{ name = "U", role = "generic", conductor = "L3" }'
    model = _model(tmp_path, _function("actuator", ports))
    assert _facts(model, "U")[1] is ConductorMark.L3


def test_a_part_stating_conductor_pe_loads_with_the_pe_mark(tmp_path):
    """R4762: PE is a conductor mark and a pin role; the part's stated `conductor` is read as the library names it."""
    body = _function("generic", '{ name = "E", role = "pe", conductor = "PE" }')
    ports = {p.name: p for p in _model(tmp_path, body).tables["port_template"].values() if isinstance(p, TerminalTemplate)}
    assert ports["E"].conductor_mark is ConductorMark.PE


_PE_PORTS = '{ name = "1", role = "internal" }, { name = "2", role = "external" }'
_PE_LINK = 'links = [{ a = "1", b = "2", kind = "conductive" }]'


def test_a_terminal_stating_potential_pe_gives_both_ports_pin_role_pe_and_keeps_its_boundary(tmp_path):
    body = _function("terminal", _PE_PORTS, _PE_LINK).replace('kind = "terminal"', 'kind = "terminal"\npotential = "PE"')
    ports = {p.name: p for p in _model(tmp_path, body).tables["port_template"].values() if isinstance(p, TerminalTemplate)}
    assert {n: (p.boundary, p.pin_role) for n, p in ports.items()} == {
        "1": (TerminalBoundary.INTERNAL, TerminalRole.PE),
        "2": (TerminalBoundary.EXTERNAL, TerminalRole.PE),
    }


def test_a_terminal_without_potential_states_no_pin_role(tmp_path):
    ports = (
        p for p in _model(tmp_path, _function("terminal", _PE_PORTS, _PE_LINK)).tables["port_template"].values() if isinstance(p, TerminalTemplate)
    )
    assert {p.pin_role for p in ports} == {None}


def test_a_terminal_port_with_role_pe_fails_lint(tmp_path):
    body = _function("terminal", '{ name = "1", role = "pe" }, { name = "2", role = "external" }')
    assert "PE_ROLE_ON_TERMINAL" in {f.code for f in fransys_parts.lint(part_root(tmp_path, _HEAD + body))}


def test_a_device_port_with_role_pe_passes_lint(tmp_path):
    body = _function("generic", '{ name = "PE", role = "pe" }')
    assert "PE_ROLE_ON_TERMINAL" not in {f.code for f in fransys_parts.lint(part_root(tmp_path, _HEAD + body))}


def test_a_bad_potential_word_is_refused(tmp_path):
    body = _function("terminal", _PE_PORTS, _PE_LINK).replace('kind = "terminal"', 'kind = "terminal"\npotential = "N"')
    assert "ENUM_VALUE" in {f.code for f in fransys_parts.lint(part_root(tmp_path, _HEAD + body))}


def test_a_bad_side_value_is_refused(tmp_path):
    body = _function("generic", '{ name = "1", role = "generic", side = "top" }')
    with pytest.raises(PartLibraryError):
        _model(tmp_path, body)


def test_a_stated_conductor_m_loads_as_the_mid_conductor(tmp_path):
    model = _model(tmp_path, _function("actuator", '{ name = "X", role = "generic", conductor = "M" }'))
    assert _facts(model, "X")[1] is ConductorMark.M


def test_the_demo_three_pole_parts_carry_pole_sides_and_conductors():
    """The demo breaker and overload state line/load and L1..L3 per pole."""
    model = freeze(fransys_parts.load_path(DEMO))
    for mpn in ("DEMO-MCB-3P", "DEMO-OVERLOAD-3P"):
        (part,) = (p for p in parts(model).values() if p.mpn == mpn)
        functions = {f.id for f in function_templates(model).values() if f.part == part.id}
        ports = [p for p in port_templates(model).values() if p.function in functions and p.name in "123456"]
        facts = {p.name: (p.side, p.conductor_mark) for p in ports}
        assert facts["1"] == (Side.A, ConductorMark.L1)
        assert facts["4"] == (Side.B, ConductorMark.L2)
        assert facts["5"] == (Side.A, ConductorMark.L3)
        assert len(facts) == 6


_TWO_PINS = '{ name = "a", marking = "1", role = "generic" }, { name = "b", marking = "2", role = "generic" }'


def test_a_conductive_link_states_its_side_a_marking_gives_none(tmp_path):
    """A conductive link is a pole by its stated sides (R2046); a protection's markings give it none."""
    links = 'links = [{ a = "a", b = "b", kind = "conductive" }]'
    model = _model(tmp_path, _function("protection", _TWO_PINS, links))
    assert _facts(model, "a")[0] is None
    stated = _TWO_PINS.replace('role = "generic" }, {', 'role = "generic", side = "line" }, {').replace(
        '"2", role = "generic"', '"2", role = "generic", side = "load"'
    )
    model = _model(tmp_path, _function("protection", stated, links))
    assert (_facts(model, "a")[0], _facts(model, "b")[0]) == (Side.A, Side.B)


def test_a_terminals_conductive_link_states_no_side(tmp_path):
    ports = _TWO_PINS
    links = 'links = [{ a = "a", b = "b", kind = "conductive" }]'
    model = _model(tmp_path, _function("terminal", ports, links))
    assert _facts(model, "a")[0] is None


def test_a_stated_source_row_loads_on_the_port_template_and_a_bad_one_is_refused(tmp_path):
    """A pin states the wiring row it sources (model-0260); an unknown row name is refused."""
    ports = '{ name = "u", role = "generic", source_row = "AC_L1" }, { name = "v", role = "generic" }'
    model = _model(tmp_path, _function("generic", ports))
    rows = {p.name: p.source_row for p in port_templates(model).values()}
    assert rows == {"u": WiringRow.AC_L1, "v": None}
    bad = ports.replace("AC_L1", "AC_L9")
    with pytest.raises(PartLibraryError):
        _model(tmp_path, _function("generic", bad))


def test_the_conductor_of_a_marking_is_the_librarys_not_a_parts_copy(tmp_path):
    """A marking the library names reaches the loaded port: the parts keep no table."""
    model = _model(tmp_path, _function("load", '{ name = "U", role = "generic" }'))
    assert _facts(model, "U") == (None, ConductorMark.L1)


def test_the_parts_lint_tables_follow_the_models_roles():
    """The rest, contact and throw sets the lint reads are the vocab tables' rows."""
    from fransys_parts import _changeover, _rest

    assert _rest._IMPLIED == {"contact_make": "open", "contact_break": "closed"}
    assert {"contact_make", "contact_break", "contact_changeover", "switch"} == _rest._CONTACTS
    assert {"common", "break", "make"} == _changeover._THROW_ROLES
    assert ({"common", "break"}, {"common", "make"}) == _changeover._CHANGEOVER_PAIRS


def test_a_common_with_two_make_throws_loads_clean(tmp_path):
    """TWO-MAKE-COMMON: the roles allow one common and two make throws (valve end switches)."""
    ports = '{ name = "B1", role = "common" }, { name = "B2", role = "make" }, { name = "B3", role = "make" }'
    links = 'links = [{ a = "B1", b = "B2", kind = "switched" }, { a = "B1", b = "B3", kind = "switched" }]\n'
    root = part_root(tmp_path, _HEAD + _function("contact_changeover", ports, links))
    assert not [f for f in fransys_parts.lint(root) if f.code.startswith("CHANGEOVER")]
    assert {"B1", "B2", "B3"} == set(_ports(freeze(fransys_parts.load_path(root)), "contact_changeover"))


def test_a_common_with_two_break_throws_is_still_refused(tmp_path):
    """The two-make rule does not weaken the lints: a throw linked to a throw is a CHANGEOVER_LINK."""
    ports = '{ name = "B1", role = "common" }, { name = "B2", role = "make" }, { name = "B3", role = "make" }'
    links = 'links = [{ a = "B2", b = "B3", kind = "switched" }]\n'
    codes = {f.code for f in fransys_parts.lint(part_root(tmp_path, _HEAD + _function("contact_changeover", ports, links)))}
    assert "CHANGEOVER_LINK" in codes
