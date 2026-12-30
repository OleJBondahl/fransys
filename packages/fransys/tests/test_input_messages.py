"""R6703: a bad input is refused where the user writes it, by a message that names the fix."""

import fransys as fr
import pytest

pytestmark = pytest.mark.wp("facade")


def _pair(d):
    return d.device("X1", "DEMO-CONN-2P").x1, d.device("X2", "DEMO-CONN-2P").x1


CASES = {
    "tag=5": (lambda d: d.device(5, "DEMO-CONN-2P"), "tag= takes a str, got 5"),
    "mounted_on": (lambda d: d.device("X1", "DEMO-CONN-2P", mounted_on="K1"), "mounted_on= takes a device"),
    "add undecorated": (lambda d: d.add(_pair, "U1"), "d.add takes a @fr.unit function first, then the tag, got function$"),
    "history": (lambda _: fr.unit("u", revision=1, interface_version=1, date="2026-01-01", text="t", by="x", history=[{"nope": 1}]), "nope"),
    "history entry": (
        lambda _: fr.unit("u", revision=1, interface_version=1, date="2026-01-01", text="t", by="x", history=["x"]),  # ty: ignore[invalid-argument-type] -- the planted error
        "history= takes a list",
    ),
    "interface": (lambda d: d.terminal_strip("X9", "DEMO-TB-2.5", count=3, interface=5), "interface= takes True, False or a tuple"),
    "bridged": (lambda d: d.terminal_strip("X9", "DEMO-TB-2.5", count=3, bridged="yes"), "bridged= takes True"),
    "mate": (lambda d: fr.mate(*[_pair(d)[0]] * 2), "two different devices"),
    "core": (lambda d: d.cable("W1", "DEMO-CBL-4G1.5").core(1, *[_pair(d)[0][1]] * 2), "two different terminals"),
    "revision": (lambda d: [d.revision(1, date="2026-01-01", text=t, created="x") for t in "ab"], "revision 1.1 is written twice"),
    "group": (lambda d: [d.group("g", t).__enter__() for t in "ab"], "group 'g' has two texts"),
    "wire": (lambda d: (p := _pair(d)) and [fr.series(p[0][1], p[1][1], wire=(c, 1)) for c in ("BU", "BK")], "wired twice"),
    "sheet of none": (lambda _: fr.layout.sheet(), "takes at least one group"),
    "order of none": (lambda _: fr.layout.order(), "takes at least one handle"),
    "sheet of a device": (lambda d: fr.layout.sheet(d.device("X1", "DEMO-CONN-2P")), "got a Device"),
    "build settings": (lambda d: getattr(fr.build, "__wrapped__", fr.build)(d, settings={}), r"settings=\) takes what fr.settings"),  # ty: ignore[invalid-argument-type] -- the planted error
}


@pytest.mark.rule("REFUSAL-NAMES-THE-FIX")
@pytest.mark.parametrize("case", CASES)
def test_a_bad_input_is_refused_by_name(case):
    call, message = CASES[case]
    with pytest.raises((fr.AuthorError, fr.SettingsError), match=message):
        call(fr.design("demo_parts"))


def test_a_freeze_error_names_each_field_value_and_line():
    d = fr.design("demo_parts")
    d.device("X1", "DEMO-CONN-2P", description=5, installed="a")  # ty: ignore[no-matching-overload] -- the planted error
    with pytest.raises(fr.FreezeError) as caught:
        fr.build(d)
    assert str(caught.value) == "2 error(s) during freeze"
    (note,) = caught.value.__notes__
    assert all(said in note for said in ("description: expected str, got int 5", "installed: expected bool, got str 'a'", f"{__file__}:")), note


def test_settings_refuses_every_fault_at_once(tmp_path):
    (tmp_path / "s.toml").write_text('[words]\nnope = "a"\nalso = "b"\n[zzz]\n', encoding="utf-8")
    with pytest.raises(fr.SettingsError, match=r'\A.*\[zzz\].*\n.*"nope".*\n.*"also".*\Z'):
        fr.settings(tmp_path / "s.toml")
