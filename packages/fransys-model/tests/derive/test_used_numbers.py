"""The numbering reads Level sets: only a code-shaped text uses a number (DESIGNATION-SCHEME)."""

from fransys_model.derive.passes.numbering_units import product_levels
from fransys_model.refdef import Aspect, Level, allocate

ONE = chr(0x661)  # Arabic-indic digit: not ASCII


def test_only_a_code_shaped_text_uses_a_number() -> None:
    texts = {"A1B", "a1", "A-1", f"A{ONE}", "A", "A2", "Main hall"}
    assert product_levels(texts) == {Level(Aspect.PRODUCT, "A", 2)}


def test_allocate_starts_at_first_and_fills_the_lowest_gap() -> None:
    taken = product_levels({"A10", "A11", "B12"})
    assert allocate(Aspect.PRODUCT, "A", taken, first=10) == 12
    assert allocate(Aspect.PRODUCT, "B", taken, first=10) == 10
    assert allocate(Aspect.PRODUCT, "C", taken, product_levels({"C1"}), first=1) == 2


def test_a_leading_zero_text_takes_its_number() -> None:
    assert allocate(Aspect.PRODUCT, "A", product_levels({"A01"})) == 2
