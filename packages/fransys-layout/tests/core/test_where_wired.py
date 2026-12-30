"""WHERE-WIRED (R6844): a repeating symbol is given once to every page its conductors reach, and reads as itself after the solve."""

from dataclasses import replace

import pytest

from fransys_layout.core import CableCore, PinRef, Size, solve
from fransys_layout.core import where_wired as module
from fransys_layout.core.annex_values import Annex
lazy from fransys_layout.core.values import PlacementProblem

from .flow_builders import OPTIONS, elem, free, net, problem

pytestmark = pytest.mark.usefixtures("by_group")


def _wired(*, repeats: bool = True, groups: tuple[str, str] = ("A", "B")) -> PlacementProblem:
    """A terminal T wired to K1 and to K2, one net on its two pins."""
    syms = [elem("K1", group=groups[0]), elem("K2", group=groups[1]), free("T", group="A", repeats=repeats)]
    return problem(syms, [net("a", "K1.s", "T.n", "T.s", "K2.n")])


@pytest.fixture
def by_group(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stand the symbols of group B on page 2, the others on page 1."""
    monkeypatch.setattr(module, "_pages", lambda got: {s.id: 2 if s.group == "B" else 1 for s in got.problem.symbols})


def test_a_repeating_symbol_is_given_once_to_each_page_its_conductors_reach() -> None:
    laid, _ = module.where_wired(_wired(), OPTIONS)
    (repeat,) = [s for s in laid.symbols if s.id not in {"K1", "K2", "T"}]
    assert repeat.group == "B"  # it stands with the neighbour it was given for
    assert set(laid.facts.far_ends) == {(PinRef("K1", "s"), PinRef("T", "n")), (PinRef(repeat.id, "s"), PinRef("K2", "n"))}
    copy = {PinRef(repeat.id, "n"), PinRef(repeat.id, "s"), PinRef("K2", "n")}
    assert [set(n.pins) for n in laid.nets] == [{PinRef("K1", "s"), PinRef("T", "n")}, copy]


def test_a_cable_core_moves_to_the_repeat_its_conductor_is_drawn_from() -> None:
    """CABLE-NAME-ON-WIRES: the name is asked for on the page that draws the core."""
    core = CableCore("c", PinRef("T", "s"), PinRef("K2", "n"), "T", "K2", {})
    laid, _ = module.where_wired(replace(_wired(), cores=(core,)), OPTIONS)
    (repeat,) = [s for s in laid.symbols if s.id not in {"K1", "K2", "T"}]
    assert [(c.a, c.b) for c in laid.cores] == [(PinRef(repeat.id, "s"), PinRef("K2", "n"))]


def test_a_repeating_symbol_no_conductor_reaches_on_its_own_page_moves_and_is_drawn_once() -> None:
    prob = problem([elem("K1", group="A"), elem("K2", group="B"), free("T", group="A", repeats=True)], [net("a", "T.s", "K2.n")])
    laid, _ = module.where_wired(prob, OPTIONS)
    assert {s.id: s.group for s in laid.symbols} == {"K1": "A", "K2": "B", "T": "B"}
    assert laid.nets == prob.nets
    assert laid.hints.apart == ()


def test_a_symbol_that_does_not_repeat_is_left_as_it_is() -> None:
    prob = _wired(repeats=False)
    assert module.where_wired(prob, OPTIONS)[0] is prob


def test_a_repeating_symbol_on_its_neighbours_page_is_drawn_once() -> None:
    prob = _wired(groups=("A", "A"))
    assert module.where_wired(prob, OPTIONS)[0] == prob


def test_the_cut_is_told_to_keep_a_symbol_and_its_repeat_on_two_pages() -> None:
    laid, _ = module.where_wired(_wired(), OPTIONS)
    assert laid.hints.apart == (frozenset(s.id for s in laid.symbols) - {"K1", "K2"},)


def test_the_layout_reads_a_repeat_as_the_symbol_it_repeats() -> None:
    layout = solve(_wired(), OPTIONS)
    assert [p.sym for pg in layout.placement.pages for p in pg.placed].count("T") == 2
    assert {n for _, n in layout.wired} <= {"", "a"}


def test_a_repeat_is_wired_only_at_the_pins_its_own_page_wires() -> None:
    wired = {(page, end.pin) for (page, end), _ in solve(_wired(), OPTIONS).wired if end.sym == "T"}
    assert wired == {(1, "n"), (2, "s")}


def test_the_measured_cut_takes_back_a_repeat_only_the_estimated_cut_asked_for(monkeypatch: pytest.MonkeyPatch) -> None:
    """R7106: the repeat held the estimated cut's page break; the measured cut holds all three symbols on one page."""
    real, asked = module.opening, list[object]()
    monkeypatch.setattr(module, "opening", lambda prob, options, measured: asked.append(measured) or real(prob, options, measured))
    monkeypatch.setattr(module, "_pages", lambda got: {s.id: 2 if s.group == "B" and asked[-1] is None else 1 for s in got.problem.symbols})
    assert [[p.sym for p in page.placed].count("T") for page in solve(_wired(), OPTIONS).placement.pages] == [1]


def test_no_problem_is_cut_twice_with_the_same_measures(monkeypatch: pytest.MonkeyPatch) -> None:
    """R7218: the solve's first round starts from the cut `where_wired` made of the problem it chose."""
    real, cuts = module.cut_pages, list[object]()
    monkeypatch.setattr(module, "cut_pages", lambda *a: cuts.append((a[2], a[4])) or real(*a))
    solve(_wired(), OPTIONS)
    assert [c for c in cuts if cuts.count(c) > 1] == []


def test_named_back_takes_the_mark_off_every_id_and_leaves_other_text() -> None:
    marked = (PinRef("T\x002", "s"), frozendict({"T\x002": frozenset({"a\x001"})}), "T 2", 3)
    assert module.named_back(marked) == (PinRef("T", "s"), frozendict({"T": frozenset({"a"})}), "T 2", 3)


@pytest.mark.parametrize(("repeats", "owners", "height"), [(True, 2, 16), (False, 1, 8)])
def test_a_repeat_is_laid_with_its_where_line_and_no_other_symbol(*, repeats: bool, owners: int, height: int) -> None:
    lined = Annex("T", Size(16, 16), None, {})
    held = Annex("T", Size(16, 8), None, {}, lined=replace(lined, alone=lined))
    laid, _ = module.where_wired(replace(_wired(repeats=repeats), annexes=(held,)), OPTIONS)
    assert [a.size.h for a in laid.annexes] == [height] * owners  # one line more from the start (R7440)
    assert all(a.alone.owner == a.owner for a in laid.annexes if a.alone)
