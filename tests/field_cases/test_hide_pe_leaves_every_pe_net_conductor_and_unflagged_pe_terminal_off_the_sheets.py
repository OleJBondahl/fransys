"""Field case: `[export] hide_pe` with a PE strip no rail flag declares, and a mixed strip holding one PE terminal.
The bug: the sheets drew each unflagged PE terminal and its wire, since only a PE-rail terminal's pins counted as PE.
Fixed by model-0504 (designer R5013), every PE-net conductor and every unflagged PE terminal it reaches is left off; the lists keep them."""

lazy from pathlib import Path

import fransys as fr
from _drawn_pages import drawn_pages
from _field_designs import fc_design
from _model_build_cover import unit_document
from fransys.colours import GNYE

from fransys_model.derive import terminal_rows, terminal_strips, wire_rows
from fransys_model.derive.designation import port_designation
from fransys_model.vocab.tables import ports


def _built(tmp_path: Path, *, hide: bool) -> fr.BuildResult:
    toml = tmp_path / f"hide-{hide}.toml"
    toml.write_text(f"[export]\nhide_pe = {str(hide).lower()}\n")
    d = fc_design("Hide PE", location="CAB")
    cab = d.location("CAB", "Cabinet")
    bar = d.terminal_strip("XPE", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5").run("PE", 3, bridged=True)
    mixed = d.terminal_strip("XM", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5")
    live, one = mixed.run("L", 2), mixed.run("PE", 1)
    motors = [d.device(f"M{k}", "DEMO-MOTOR-4KW") for k in (1, 2, 3, 4)]
    for motor, terminal in zip(motors, [bar[1], bar[2], bar[3], one[1]], strict=True):
        fr.series(motor.motor["PE"], terminal.outer, wire=(GNYE, 2.5))
        fr.earth(motor.motor["PE"], terminal)
    for k, motor in enumerate(motors[:2], 1):
        fr.series(live[k].outer, motor.motor["U"], wire=("BK", 1.5))
    return fr.build(d, unit_document(cab), settings=fr.settings(toml))


def _ink(result: fr.BuildResult) -> tuple[list[str], list[str]]:
    """The PE terminals the sheets draw (by designation) and the nets of the PE wires they draw."""
    model = result.model
    on_pe = {p.value: port_designation(model, p) for p in ports(model) if ":PE:" in port_designation(model, p)}
    pages = drawn_pages(model).values()
    terminals = [on_pe[q] for dr in pages for s in dr.symbols if s.key == "terminal" for q in s.ports if q in on_pe]
    return sorted(terminals), [w.net for dr in pages for w in dr.wires if "PE" in w.net]


def test_hide_pe_draws_no_pe_terminal_or_conductor_and_the_lists_keep_them(tmp_path: Path) -> None:
    """A PE terminal of an unflagged strip and its wire stay on no sheet, no connection is missing, and the lists are those of hide_pe off."""
    shown, hidden = _built(tmp_path, hide=False), _built(tmp_path, hide=True)
    assert all(_ink(shown))
    assert _ink(hidden) == ([], [])
    assert "CONNECTION_NOT_DRAWN" not in {f.code for f in hidden.findings}
    assert wire_rows(shown.model) == wire_rows(hidden.model)
    assert [terminal_rows(shown.model, x) for x in terminal_strips(shown.model)] == [
        terminal_rows(hidden.model, x) for x in terminal_strips(hidden.model)
    ]
