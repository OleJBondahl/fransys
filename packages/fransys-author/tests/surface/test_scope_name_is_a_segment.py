"""R5462: a scope name is the designation segment; refdef's Level refuses the unprintable, `C01` is `C1`."""

import pytest
from fransys_author import AuthorError
from fransys_author.surface import design

lazy from fransys_model.kernel import Draft
lazy from fransys_model.vocab import AspectNode


@pytest.mark.parametrize("name", ["C1", "Main hall", "K0", "HOLD", "C01"])
def test_a_code_or_a_plain_label_is_a_scope_name(parts: Draft, name: str) -> None:
    d = design(parts)
    d.location(name, "x")
    with d.group(name, "x"):
        pass


@pytest.mark.parametrize("name", ["A-B", " C1", "C1 ", "c1", "A.B", ""])
def test_a_name_refdef_refuses_is_refused_with_a_fix(parts: Draft, name: str) -> None:
    d = design(parts)
    before = d.draft().records()
    with pytest.raises(AuthorError):
        d.location(name, "x")
    with pytest.raises(AuthorError), d.group(name, "x"):
        pass
    assert d.draft().records() == before


def test_a_padded_name_prints_without_its_zeros(parts: Draft) -> None:
    d = design(parts)
    d.location("C01", "x")
    assert [r.label.text for r in d.draft().records() if isinstance(r, AspectNode)] == ["C1"]


def test_c1_and_c01_in_one_scope_are_a_duplicate(parts: Draft) -> None:
    d = design(parts)
    d.location("C1", "first")
    with pytest.raises(AuthorError):
        d.location("C01", "second")


def test_a_second_spelling_is_refused_naming_the_fix_and_the_same_spelling_is_idempotent(parts: Draft) -> None:
    d = design(parts)
    d.location("C1", "same")
    d.location("C1", "same")
    with pytest.raises(AuthorError, match="write C1 as first declared"):
        d.location("C01", "same")
    with d.group("C01", "x"):
        pass
    with pytest.raises(AuthorError, match="write C01 as first declared"), d.group("C1", "x"):
        pass
