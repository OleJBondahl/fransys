"""One can-fail test and one clean twin per lint code.

Every test builds a small library in `tmp_path`: a `library.toml` and, unless a test is
about `library.toml` itself, one part file under `parts/`. `_codes` reads back the set of
"""

import itertools

import fransys_parts
import pytest

from fransys_model.kernel import Severity

_LIBRARY = 'schema = 2\nname = "l"\nversion = "0.1.0"\ndescription = "d"\n'
_roots = itertools.count()

# A minimal, lint-clean part file: one function, one port, no facets.
_CLEAN_PART = """schema = 2

[part]
mpn = "X-1"
manufacturer = "Demo"
description = "d"
category = "generic"
class_code = "X"

[[function]]
name = "f1"
kind = "generic"
ports = [{ name = "1", role = "generic" }]
"""

_LINK_1_2 = 'links = [{ a = "1", b = "2", kind = "conductive" }]'


def _root(tmp_path, *, library=_LIBRARY, parts=None, file_name="p.toml"):
    root = tmp_path / f"lib-{next(_roots)}"
    root.mkdir()
    (root / "library.toml").write_text(library)
    parts_dir = root / "parts"
    parts_dir.mkdir()
    if parts is None:
        parts = {file_name: _CLEAN_PART}
    for name, text in parts.items():
        (parts_dir / name).write_text(text)
    return root


def _findings(root):
    return fransys_parts.lint(root)


def _codes(root):
    return {f.code for f in _findings(root)}


def test_toml_invalid(tmp_path):
    root = _root(tmp_path, parts={"p.toml": "schema = 2\n[part\n"})
    findings = _findings(root)
    assert "TOML_INVALID" in _codes(root)
    assert "TOML_INVALID" not in _codes(_root(tmp_path))
    assert findings[0].message.startswith("parts/p.toml:1: ")


def test_file_unreadable(tmp_path):
    """A non-UTF-8 file is a finding, not a crash out of `lint`."""
    root = _root(tmp_path)
    (root / "parts" / "p.toml").write_bytes(b"\xb5")
    findings = _findings(root)
    assert [f.code for f in findings] == ["FILE_UNREADABLE"]
    assert findings[0].severity is Severity.ERROR
    assert "FILE_UNREADABLE" not in _codes(_root(tmp_path))
    assert findings[0].message.startswith("parts/p.toml:1: ")


def test_schema_unsupported_on_library(tmp_path):
    root = _root(tmp_path, library='schema = 3\nname = "l"\nversion = "0.1.0"\ndescription = "d"\n')
    assert "SCHEMA_UNSUPPORTED" in _codes(root)
    assert "SCHEMA_UNSUPPORTED" not in _codes(_root(tmp_path))


def test_schema_1_library_is_part_schema_old_with_the_hand_rewrite(tmp_path):
    root = _root(tmp_path, library='schema = 1\nname = "l"\nversion = "0.1.0"\ndescription = "d"\n')
    old = [f for f in fransys_parts.lint(root) if f.code == "PART_SCHEMA_OLD"]
    assert old
    assert "schema = 2" in old[0].fix


def test_table_unknown(tmp_path):
    broken = _CLEAN_PART + "\n[bogus]\nx = 1\n"
    root = _root(tmp_path, parts={"p.toml": broken})
    assert "TABLE_UNKNOWN" in _codes(root)
    assert "TABLE_UNKNOWN" not in _codes(_root(tmp_path))


def test_table_unknown_array_reports_its_own_header_line(tmp_path):
    broken = _CLEAN_PART + '\n[[bogus]]\nx = "1"\n'
    root = _root(tmp_path, parts={"p.toml": broken})
    (finding,) = [f for f in _findings(root) if f.code == "TABLE_UNKNOWN"]
    line = int(finding.message.split(":")[1])
    assert broken.splitlines()[line - 1] == "[[bogus]]"


def test_multiline_string(tmp_path):
    """The check is made on the parsed value, so a genuine embedded line break is needed."""
    broken = _CLEAN_PART.replace('description = "d"', 'description = """line one\nline two"""')
    root = _root(tmp_path, parts={"p.toml": broken})
    assert "MULTILINE_STRING" in _codes(root)
    assert "MULTILINE_STRING" not in _codes(_root(tmp_path))


def test_links_with_no_ports_key_reports_link_port_unknown_not_a_crash(tmp_path):
    """A function with `links` but no `ports` key at all must not crash `_check_links`."""
    part = _PART_HEAD + '[[function]]\nname = "f1"\nkind = "generic"\n' + _LINK_1_2 + "\n"
    root = _root(tmp_path, parts={"p.toml": part})
    findings = _findings(root)
    assert "LINK_TERMINAL_UNKNOWN" in {f.code for f in findings}


_PART_HEAD = _CLEAN_PART[: _CLEAN_PART.index("[[function]]")]


_SIX_CORES = '["WH", "BN", "WH", "BN", "SH", "SH"]'


def _pair_part(pairs, colours=_SIX_CORES):
    """A cable part whose `[cable_product]` carries `pairs` (inline-table text) over six cores."""
    cable = _CLEAN_PART.replace('category = "generic"', 'category = "cable"')
    return cable + f'\n[cable_product]\ncore_count = 6\ncore_colours = {colours}\ncross_section_mm2 = "0.75"\nshielded = false\npairs = {pairs}\n'


def _pair_codes(tmp_path, pairs, colours=_SIX_CORES):
    return _codes(_root(tmp_path, parts={"p.toml": _pair_part(pairs, colours)}))


def test_cable_pair_valid_gives_no_pair_finding(tmp_path):
    """Two pairs with screens 5 and 6, and an `SH` core (none here) named by no pair is fine."""
    valid = "[{ cores = [1, 2], screen = 5 }, { cores = [3, 4], screen = 6 }]"
    assert "CABLE_PAIR_INVALID" not in _pair_codes(tmp_path, valid)


def test_cable_pair_core_out_of_range(tmp_path):
    # MUTATION: drop the `core <= len(colours)` bound, so core 7 passes as a valid index
    assert "CABLE_PAIR_INVALID" in _pair_codes(tmp_path, "[{ cores = [1, 7] }]")


def test_cable_pair_not_two_cores(tmp_path):
    # MUTATION: accept any length of `cores`, so a three-core pair passes
    assert "CABLE_PAIR_INVALID" in _pair_codes(tmp_path, "[{ cores = [1, 2, 3] }]")


def test_cable_pair_core_in_two_pairs(tmp_path):
    # MUTATION: count each pair's cores separately, so core 2 named by two pairs passes
    assert "CABLE_PAIR_INVALID" in _pair_codes(tmp_path, "[{ cores = [1, 2] }, { cores = [2, 4] }]")


def test_cable_pair_core_is_sh(tmp_path):
    # MUTATION: skip the `colours[core - 1] == "SH"` test, so core 5 (SH) in a pair passes
    assert "CABLE_PAIR_INVALID" in _pair_codes(tmp_path, "[{ cores = [1, 5] }]")


def test_cable_pair_screen_not_sh(tmp_path):
    # MUTATION: stop checking the screen's colour, so core 3 (WH) as a screen passes
    assert "CABLE_PAIR_INVALID" in _pair_codes(tmp_path, "[{ cores = [1, 2], screen = 3 }]")


def test_cable_pair_screen_named_twice(tmp_path):
    # MUTATION: drop the `_repeated(screens)` report, so SH core 5 named by two pairs passes
    pairs = "[{ cores = [1, 2], screen = 5 }, { cores = [3, 4], screen = 5 }]"
    assert "CABLE_PAIR_INVALID" in _pair_codes(tmp_path, pairs)


def test_a_generic_function_with_no_ports_is_still_refused(tmp_path):
    part = _PART_HEAD + '[[function]]\nname = "f1"\nkind = "generic"\nports = []\n'
    assert "FUNCTION_WITHOUT_TERMINALS" in _codes(_root(tmp_path, parts={"p.toml": part}))


_OPERATED_HEAD = _PART_HEAD.replace('class_code = "X"\n', 'class_code = "X"\noperated_by = "mushroom"\n')


@pytest.mark.parametrize("word", ["push", "mushroom", "turn", "position"])
def test_operated_by_head_without_function_lints_clean(tmp_path, word):
    """A head sold apart from its blocks states `operated_by` and has no `[[function]]`."""
    from fransys_model.elecdef import ActuatorKind
    from fransys_model.kernel import freeze
    from fransys_model.vocab.tables import parts

    root = _root(tmp_path, parts={"p.toml": _OPERATED_HEAD.replace("mushroom", word)})
    assert "ENUM_VALUE" not in _codes(root)
    assert not _findings(root)
    (part,) = parts(freeze(fransys_parts.load_path(root))).values()
    assert part.operated_by is ActuatorKind[word.upper()]


def test_operated_by_unknown_value_is_an_enum_error(tmp_path):
    """`pull` is an `ActuatorKind` a parts file may not state: the enum check reports it as an error."""
    root = _root(tmp_path, parts={"p.toml": _OPERATED_HEAD.replace('"mushroom"', '"pull"')})
    assert "ENUM_VALUE" in _codes(root)
    assert Severity.ERROR in {f.severity for f in _findings(root) if f.code == "ENUM_VALUE"}


def test_part_without_operated_by_loads_none(tmp_path):
    """A part that does not state `operated_by` loads with `None`: not stated."""
    from fransys_model.kernel import freeze
    from fransys_model.vocab.tables import parts

    (part,) = parts(freeze(fransys_parts.load_path(_root(tmp_path)))).values()
    assert part.operated_by is None


def test_class_code_letter_rules_come_from_refdef_standard(tmp_path):
    """A code with an A (QA, MA) and an out-of-table code (J) pass; I or O anywhere and a bad shape are CLASS_CODE findings (R4761)."""
    accepted = ["QA", "MA", "A", "BA", "J", "KZ", "K"]
    refused = {
        "I": "forbidden by",
        "O": "forbidden by",
        "QI": "forbidden by",
        "OK": "forbidden by",
        "": "must be",
        "k": "must be",
        "KKKK": "must be",
        "A1": "must be",
        "DX": "is not a class",
    }
    for code in [*accepted, *refused]:
        part = _CLEAN_PART.replace('class_code = "X"', f'class_code = "{code}"')
        found = [f.message for f in _findings(_root(tmp_path, parts={"p.toml": part})) if f.code == "CLASS_CODE"]
        assert (len(found) == 1 and refused[code] in found[0]) if code in refused else not found, code
    assert "CLASS_CODE" not in _codes(_root(tmp_path))


def test_loading_a_schema_1_library_raises_with_part_schema_old(tmp_path):
    root = _root(tmp_path, library='schema = 1\nname = "l"\nversion = "0.1.0"\ndescription = "d"\n')
    with pytest.raises(fransys_parts.PartLibraryError) as caught:
        fransys_parts.load_path(root)
    assert "PART_SCHEMA_OLD" in {f.code for f in caught.value.findings}


def test_a_catalogue_description_loads_and_none_when_the_part_states_none(tmp_path):
    """`catalogue_description` is the maker's wording, apart from `description`; absent it is `None`."""
    from fransys_model.kernel import freeze
    from fransys_model.vocab.tables import parts

    stated = _PART_HEAD.replace('class_code = "X"\n', 'class_code = "X"\ncatalogue_description = "2-channel analog input"\n')
    root = _root(tmp_path, parts={"p.toml": stated})
    assert not _findings(root)
    (part,) = parts(freeze(fransys_parts.load_path(root))).values()
    assert (part.catalogue_description, part.description != part.catalogue_description) == ("2-channel analog input", True)
    bare_dir = tmp_path / "bare"
    bare_dir.mkdir()
    (bare,) = parts(freeze(fransys_parts.load_path(_root(bare_dir)))).values()
    assert bare.catalogue_description is None


def test_a_part_value_loads_and_a_non_string_value_is_refused(tmp_path):
    """`value` is typed text (R4199): absent it is `""`; a number is `FIELD_TYPE` (VALUE-TEXT)."""
    from fransys_model.kernel import freeze
    from fransys_model.vocab.tables import parts

    stated = _PART_HEAD.replace('class_code = "X"\n', 'class_code = "X"\nvalue = "10k"\n')
    root = _root(tmp_path, parts={"p.toml": stated})
    assert not _findings(root)
    (part,) = parts(freeze(fransys_parts.load_path(root))).values()
    assert part.value == "10k"
    bare_dir = tmp_path / "bare"
    bare_dir.mkdir()
    (bare,) = parts(freeze(fransys_parts.load_path(_root(bare_dir)))).values()
    assert bare.value == ""
    bad_dir = tmp_path / "bad"
    bad_dir.mkdir()
    bad = _PART_HEAD.replace('class_code = "X"\n', 'class_code = "X"\nvalue = 10\n')
    assert "FIELD_TYPE" in _codes(_root(bad_dir, parts={"p.toml": bad}))


_SIGNAL_FN = '\n[[function]]\nname = "f2"\nkind = "signal"\nports = [{ name = "2", role = "generic" }]\n'


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ('\n[function.signal]\nsignal = "do"\noutput = "transistor"\n', None),
        ("", "FIELD_MISSING"),
        ('\n[function.signal]\nsignal = "volt"\n', "ENUM_VALUE"),
        ('\n[function.signal]\nsignal = "do"\noutput = "valve"\n', "ENUM_VALUE"),
    ],
    ids=["clean", "no-table", "unknown-signal", "unknown-output"],
)
def test_a_signal_function_states_its_signal_table(tmp_path, body, code):
    found = _codes(_root(tmp_path, parts={"p.toml": _CLEAN_PART + _SIGNAL_FN + body}))
    assert (code in found) if code else not found


def test_a_signal_table_on_another_kind_is_a_facet_kind_mismatch(tmp_path):
    part = _CLEAN_PART + '\n[function.signal]\nsignal = "di"\n'
    assert "FACET_KIND_MISMATCH" in _codes(_root(tmp_path, parts={"p.toml": part}))


def test_a_signal_table_loads_as_a_signal_facet(tmp_path):
    from fransys_model.elecdef import OutputKind, Signal
    from fransys_model.kernel import freeze
    from fransys_model.vocab import SignalFacet
    from fransys_model.vocab.tables import facets_of

    part = _CLEAN_PART + _SIGNAL_FN + '\n[function.signal]\nsignal = "do"\noutput = "triac"\n'
    root = _root(tmp_path, parts={"p.toml": part})
    (facet,) = facets_of(freeze(fransys_parts.load_path(root)), SignalFacet).values()
    assert (facet.signal, facet.output) == (Signal.DO, OutputKind.TRIAC)


def test_the_old_gauge_mm2_key_is_refused_naming_cross_section_mm2(tmp_path):
    """IEC-RENAMES-1: no alias for the renamed key; the refusal names the new one."""
    part = _pair_part("[]").replace("cross_section_mm2", "gauge_mm2")
    findings = [f for f in _findings(_root(tmp_path, parts={"p.toml": part})) if f.code == "FIELD_UNKNOWN"]
    assert [f.message for f in findings if "gauge_mm2" in f.message and "`cross_section_mm2`" in f.message]


def test_unknown_class_text_lists_scheme_codes_of_the_first_letter_else_the_one_letter_codes(tmp_path):
    """An off-table code is a CLASS_CODE ERROR naming the fix in index order; J, a scheme code, passes (R4865)."""
    expected = {"KQ": "use one of K, KE, KF, KG, KH, KJ, KZ", "ZZ": "use one of A, B, C, E, F, G, H, K, M, N, P, Q, R, S, T, U, W, X, J"}
    for code, fix in expected.items():
        part = _CLEAN_PART.replace('class_code = "X"', f'class_code = "{code}"')
        found = [f for f in _findings(_root(tmp_path, parts={"p.toml": part})) if f.code == "CLASS_CODE"]
        assert [f.severity.name for f in found] == ["ERROR"], code
        assert found[0].message.endswith(fix), code
    part = _CLEAN_PART.replace('class_code = "X"', 'class_code = "J"')
    assert not [f for f in _findings(_root(tmp_path, parts={"p.toml": part})) if f.code == "CLASS_CODE"]


_TERMINAL = (
    '[[function]]\nname = "terminal"\nkind = "terminal"\n'
    'ports = [{ name = "internal", role = "internal" }, { name = "external", role = "external" }]\n'
)


@pytest.mark.parametrize("links", ["", "links = []\n"])
def test_a_two_pin_terminal_with_no_link_is_refused_with_the_entry_to_add(tmp_path, links):
    """R5190: a terminal states what it is as sold, so its link is never guessed."""
    root = _root(tmp_path, parts={"p.toml": _PART_HEAD + _TERMINAL + links})
    (finding,) = [f for f in _findings(root) if f.code == "TERMINAL_BLOCK_WITHOUT_LINK"]
    assert finding.severity is Severity.ERROR
    assert 'links = [{ a = "internal", b = "external", kind = "conductive" }]' in finding.message
    linked = _PART_HEAD + _TERMINAL + 'links = [{ a = "internal", b = "external", kind = "protective" }]\n'
    assert "TERMINAL_BLOCK_WITHOUT_LINK" not in _codes(_root(tmp_path, parts={"p.toml": linked}))


def test_a_terminal_with_a_switched_link_is_refused_since_no_symbol_draws_it(tmp_path):
    """R5198: a disconnect terminal has no symbol; the refusal names the kinds a terminal states."""
    link = 'links = [{ a = "internal", b = "external", kind = "switched", rest = "closed" }]\n'
    (finding,) = [f for f in _findings(_root(tmp_path, parts={"p.toml": _PART_HEAD + _TERMINAL + link})) if f.code == "TERMINAL_BLOCK_LINK_SWITCHED"]
    assert finding.severity is Severity.ERROR
    assert '"conductive" or "protective"' in finding.message
    linked = _PART_HEAD + _TERMINAL + 'links = [{ a = "internal", b = "external", kind = "protective" }]\n'
    assert "TERMINAL_BLOCK_LINK_SWITCHED" not in _codes(_root(tmp_path, parts={"p.toml": linked}))


@pytest.mark.parametrize(("units", "codes"), [(2, set()), (0, {"FIELD_TYPE"}), (-1, {"FIELD_TYPE"})])
def test_clamping_units_below_one_are_refused(tmp_path, units, codes):
    """R7459: a port states the clamping units on its side of one terminal, one or more."""
    ports = _TERMINAL.replace('role = "internal" }', f'role = "internal", clamping_units = {units} }}')
    link = 'links = [{ a = "internal", b = "external", kind = "conductive" }]\n'
    assert _codes(_root(tmp_path, parts={"p.toml": _PART_HEAD + ports + link})) == codes


_SUPPLY = '\n[[supply]]\nsupplier = "Demo Supply"\nsupplier_part_number = "{}"\n'


def test_a_part_with_two_supplies_of_one_supplier_is_refused_naming_part_and_supplier(tmp_path):
    """One supplier, one number (R5219): the BOM column prints one number per part."""
    part = _CLEAN_PART + _SUPPLY.format("DS-1") + _SUPPLY.format("DS-2")
    found = [f for f in _findings(_root(tmp_path, parts={"p.toml": part})) if f.code == "SUPPLY_DUPLICATE"]
    assert [f.severity.name for f in found] == ["ERROR"]
    assert "'X-1'" in found[0].message
    assert "'Demo Supply'" in found[0].message
    clean = _CLEAN_PART + _SUPPLY.format("DS-1") + _SUPPLY.format("DS-2").replace("Demo Supply", "Other")
    assert "SUPPLY_DUPLICATE" not in _codes(_root(tmp_path, parts={"p.toml": clean}))
