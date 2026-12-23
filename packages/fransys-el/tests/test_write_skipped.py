"""`skipped_findings` (model-0314): one finding per `Skipped`, at its code's registered level."""

import pytest
from fransys_el import ProblemError, skipped_findings
from fransys_el.drawn_identity import net_text
from fransys_el.placement_nets import net_ports
from fransys_el.placement_skips import (
    FUNCTION_WITHOUT_SYMBOL,
    NODE_UNDER_TWO_DRAWN_PINS,
    NOT_SERIES_PARALLEL,
    Skipped,
)
from placement_fixtures import planted_model

from fransys_model.derive import function_designation, port_designation
from fransys_model.kernel import Severity, render_id
from fransys_model.vocab import functions, terminals


@pytest.mark.rule("G01-CONNECTED")
@pytest.mark.parametrize(
    ("unsymbolled", "lone"),
    [pytest.param(FUNCTION_WITHOUT_SYMBOL, NODE_UNDER_TWO_DRAWN_PINS, marks=pytest.mark.rule("SKIPPED-REASONS"), id="SKIPPED-REASONS")],
)
def test_a_function_without_symbol_is_an_error_and_a_net_under_two_pins_an_error(unsymbolled, lone) -> None:
    model = planted_model()
    by_name = {port_designation(model, p): p for p in terminals(model)}
    named = by_name["-K1:A1"]
    function = terminals(model)[named].function
    port = net_ports(model)[net_text(model, named)]  # the finding names the net's lead port
    found = skipped_findings(
        model,
        [
            Skipped("function", render_id(function), unsymbolled),
            Skipped("net", net_text(model, port), lone),
        ],
    )
    assert [(f.code, f.severity) for f in found] == [
        ("FUNCTION_NOT_DRAWN", Severity.ERROR),
        ("NODE_NOT_DRAWN", Severity.ERROR),
    ]
    assert [f.subjects for f in found] == [(function,), (port,)]
    assert unsymbolled in found[0].message
    assert lone in found[1].message
    assert port_designation(model, port) in found[1].message
    assert "second drawn pin" in found[1].fix


def test_a_skipped_the_model_does_not_hold_is_refused() -> None:
    with pytest.raises(ProblemError, match="skipped function"):
        skipped_findings(planted_model(), [Skipped("function", "function:nope", FUNCTION_WITHOUT_SYMBOL)])


@pytest.mark.rule("SERIES-PARALLEL")
def test_a_non_series_parallel_region_is_one_note_naming_each_of_its_functions() -> None:
    """Catches a region dropped silently, or named by its first function only."""
    model = planted_model()
    first, second = list(functions(model))[:2]
    skipped = Skipped("region", render_id(first), NOT_SERIES_PARALLEL, (render_id(second),))
    (found,) = skipped_findings(model, [skipped])
    assert (found.code, found.severity) == ("NOT_SERIES_PARALLEL", Severity.INFO)
    assert found.subjects == (first, second)
    assert function_designation(model, first) in found.message
    assert function_designation(model, second) in found.message
    assert "CONNECTION_NOT_DRAWN" in found.fix


def test_a_non_series_parallel_region_naming_an_id_the_model_lacks_is_refused() -> None:
    """Catches `all` read as `any`: a region with one missing member must not be named."""
    model = planted_model()
    first = next(iter(functions(model)))
    with pytest.raises(ProblemError, match="skipped region"):
        skipped_findings(model, [Skipped("region", render_id(first), NOT_SERIES_PARALLEL, ("function:nope",))])


def test_an_unwired_function_is_a_warning_naming_it_and_a_second_pin_is_not_asked() -> None:
    from fransys_el.placement_skips import FUNCTION_UNWIRED

    model = planted_model()
    function = next(iter(functions(model)))
    (found,) = skipped_findings(model, [Skipped("function", render_id(function), FUNCTION_UNWIRED)])
    assert (found.code, found.severity) == ("FUNCTION_NOT_WIRED", Severity.WARNING)
    assert found.subjects == (function,)
    assert function_designation(model, function) in found.message
