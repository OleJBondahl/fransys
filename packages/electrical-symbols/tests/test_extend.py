"""`extend` joins a user's own symbol set to the library through symdef's checks; the version names it."""

import tomllib
from pathlib import Path

import pytest
from symdef import LibraryError

from electrical_symbols import LIBRARY, LIBRARY_VERSION, extend, library_version
from electrical_symbols._rules import NUMBER_PATTERN, REQUIRED_SLOTS

ROOT = Path(__file__).parents[1]
OWN = {path.stem: path.read_text(encoding="utf-8") for path in (ROOT.parents[1] / "examples/demo-parts/demo_parts/symbols").glob("*.toml")}
BOX = OWN["valve-box"]


def _rules(texts: dict[str, str], standard: str = "own") -> set[str]:
    with pytest.raises(LibraryError) as raised:
        extend(LIBRARY, texts, standard=standard)
    return {finding.rule for finding in raised.value.findings}


def test_the_set_joins_the_library_and_a_composite_uses_a_standard_symbol():
    merged = extend(LIBRARY, OWN, standard="own")
    assert len(merged) == len(LIBRARY) + 2
    assert {port.id for port in merged.get("valve-make").ports} == {"in", "out"}
    assert extend(LIBRARY, {}, standard="own") is LIBRARY


@pytest.mark.rule("CONSUMER-SYMBOLS")
def test_a_standard_symbol_s_name_is_refused_not_shadowed():
    """Can-fail: without the refusal the file silently replaces the standard `make-contact`."""
    assert _rules({"make-contact": BOX.replace('"valve-box"', '"make-contact"')}) == {"clash"}


@pytest.mark.rule("CONSUMER-SYMBOLS")
def test_bad_toml_a_lint_error_and_a_foreign_standard_are_refused():
    assert _rules({"valve-box": "schema = = 1\n"}) == {"schema"}
    bad = BOX.replace("[0, -2]", "[0.3, -2]").replace('"marking.b" =', "# ")
    assert {"port-off-wiring-grid", "slot-missing"} <= _rules({"valve-box": bad})
    assert _rules({"valve-box": BOX}, standard="mine") == {"metadata"}
    assert _rules({"valve-box": BOX}, standard=LIBRARY.standard) == {"metadata"}


@pytest.mark.rule("CONSUMER-SYMBOLS")
def test_the_version_names_the_set_by_its_hash():
    base = f"electrical-symbols {LIBRARY_VERSION} / symdef "
    assert library_version().startswith(base)
    assert "+" not in library_version(LIBRARY.with_settings())
    own = library_version(extend(LIBRARY, OWN, standard="own"))
    assert own.startswith(f"{library_version()} + own ")
    assert own == library_version(extend(LIBRARY, dict(OWN), standard="own"))
    moved = {**OWN, "valve-box": BOX.replace("[-2.5, 0]", "[-3, 0]")}
    assert library_version(extend(LIBRARY, moved, standard="own")) != own


def test_the_rules_module_is_library_toml_s():
    config = tomllib.loads((ROOT / "library.toml").read_text(encoding="utf-8"))
    assert (config["number_pattern"], tuple(config["rules"]["required_slots"])) == (NUMBER_PATTERN, REQUIRED_SLOTS)
