"""`rack_modules_for_cdp` keeps channel-bearing modules, counts them per mpn, and gives each channel its CDP kind and nr."""

import dataclasses
import itertools

import pytest
from rack_builders import build_racks

from fransys_model.derive import cdp_kind, cdp_module_name, rack_modules_for_cdp
from fransys_model.derive.cdp_name import cdp_name
from fransys_model.elecdef import Signal


def test_only_modules_with_channels_are_kept_in_rack_order_with_an_ordinal_per_mpn():
    racks = build_racks()
    found = rack_modules_for_cdp(racks.model, racks.rack)
    assert [entry.module.module for entry in found] == list(racks.modules_in_rack_order)
    assert [entry.ordinal for entry in found] == [0, 1]
    assert racks.coupler not in {entry.module.module for entry in found}


def test_the_ordinal_restarts_in_another_rack():
    racks = build_racks()
    (only,) = rack_modules_for_cdp(racks.model, racks.first_rack)
    assert only.module.module == racks.first_rack_module
    assert only.ordinal == 0


def test_a_module_of_one_kind_names_it_and_its_channels_count_from_zero():
    racks = build_racks()
    found = rack_modules_for_cdp(racks.model, racks.rack)
    assert {e.cdp_kind for e in found} == {"DI"}
    assert [[(c.cdp_kind, c.nr) for c in e.channels] for e in found][1] == [("DI", 0), ("DI", 1)]


@pytest.mark.parametrize(
    ("signal", "kind"),
    [
        (Signal.DI, "DI"),
        (Signal.DO, "DO"),
        (Signal.RELAY, "DO"),
        (Signal.AI_CURRENT, "AI"),
        (Signal.AI_VOLTAGE, "AI"),
        (Signal.RTD, "AI"),
        (Signal.AO_CURRENT, "AO"),
        (Signal.AO_VOLTAGE, "AO"),
    ],
)
def test_the_cdp_kind_is_the_form_and_the_direction_of_the_signal(signal, kind):
    assert cdp_kind(signal) == kind


@pytest.mark.parametrize(
    ("text", "name"),
    [("Door", "Door"), ("Door!", "Door"), ("B-1", "B_1"), ("a  b", "a_b"), ("__x__", "x"), ("1st", "N_1st"), ("Ä1", "N_1"), ("!!!", ""), ("", "")],
)
def test_the_cdp_name_keeps_letters_digits_and_underscores_only(text, name):
    assert cdp_name(text) == name


def _base():
    racks = build_racks()
    return rack_modules_for_cdp(racks.model, racks.rack)[0]


def _entry(base, mpn, kind, ordinal):
    return dataclasses.replace(base, module=dataclasses.replace(base.module, mpn=mpn), cdp_kind=kind, ordinal=ordinal)


def test_the_module_names_of_a_rack_are_unique_over_every_small_grid():
    base = _base()
    for mpns in range(1, 4):
        for kinds in itertools.product((None, "DI", "DO"), repeat=4):
            entries = [_entry(base, f"750-{m}", kind, o) for m in range(mpns) for o, kind in enumerate(kinds)]
            names = [cdp_module_name(entry) for entry in entries]
            assert len(set(names)) == len(names)


def test_a_mixed_module_is_bare_at_ordinal_0_and_lettered_after():
    base = _base()
    assert [cdp_module_name(_entry(base, "750-X", None, o)) for o in (0, 1, 26)] == ["750-X", "750-X_b", "750-X_aa"]


@pytest.mark.parametrize(("ordinal", "letters"), [(0, "a"), (25, "z"), (26, "aa"), (702, "aaa")])
def test_the_letters_of_an_ordinal_run_a_to_z_then_aa_then_aaa(ordinal, letters):
    base = _base()
    assert cdp_module_name(_entry(base, "750-X", "DI", ordinal)) == f"750-X_{base.size}DI_{letters}"
