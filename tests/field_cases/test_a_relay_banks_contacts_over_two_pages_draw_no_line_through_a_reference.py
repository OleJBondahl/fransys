"""Field case (R7172): contacts of a relay bank over two pages; no line runs through a copied page reference."""

from _bank_case import built_bank


def test_no_wire_runs_over_a_reference_of_a_bank_of_twenty_two() -> None:
    built = built_bank(22)
    assert len(built.page_svgs) > 1
    assert [f.message for f in built.findings if f.code == "WIRE_OVER_REFERENCE"] == []
