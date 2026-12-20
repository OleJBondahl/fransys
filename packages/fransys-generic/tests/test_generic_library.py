"""The shipped generic part library resolves and loads as a part library (spec GENERIC-PARTS P3)."""

import fransys_parts

from fransys_model.vocab import Part, PartLibrary


def test_the_generic_library_resolves_to_a_folder_holding_its_library_file():
    with fransys_parts.library_root("fransys_generic") as root:
        assert (root / "library.toml").is_file()


def test_the_generic_library_loads_with_its_name():
    libraries = [r for r in fransys_parts.load("fransys_generic").records() if isinstance(r, PartLibrary)]
    assert [r.name for r in libraries] == ["fransys-generic"]


_PARTS = (
    "cable-2x2x0_5",
    "cable-2x2x0_5-screened",
    "cable-3g1_5",
    "cable-4g2_5",
    "cable-5x2_5",
    "connector-2p",
    "connector-4p",
    "connector-8p",
    "contactor-3p",
    "contactor-3p-1no",
    "emergency-stop",
    "fuse-holder",
    "fuse-link",
    "mcb-1p",
    "mcb-2p",
    "mcb-3p",
    "mcb-3pn",
    "motor-3ph",
    "overload-relay",
    "pilot-lamp",
    "plc-ai-8ch",
    "plc-di-8ch",
    "plc-do-8ch",
    "psu-24v",
    "push-button-nc",
    "push-button-no",
    "rcd-2p",
    "rcd-4p",
    "relay-1co",
    "relay-2co",
    "selector-switch",
    "sensor-pnp-3w",
    "terminal-feedthrough",
    "terminal-pe",
    "transmitter-2w",
)


def test_the_generic_library_lints_clean_and_no_part_has_an_mpn():
    with fransys_parts.library_root("fransys_generic") as root:
        assert fransys_parts.lint(root) == ()
    found = [r for r in fransys_parts.load("fransys_generic").records() if isinstance(r, Part)]
    assert sorted(p.key[2] for p in found) == sorted(_PARTS)
    assert [(p.mpn, p.manufacturer) for p in found] == [(None, None)] * len(_PARTS)
