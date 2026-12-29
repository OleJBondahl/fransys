"""A group's title prints on its first page only; a later page of it prints `continued_heading` (PAGE-TITLE, designer R5704)."""

import itertools
from typing import TYPE_CHECKING

import fransys as fr
import pytest
from _factory import built as built_once
from _model_build_cover import CABINET_PAGES

from fransys_model.derive import continued_heading, page_title
from fransys_model.layout import Page, layout_of

if TYPE_CHECKING:
    from pathlib import Path

    from fransys_model.kernel import Model


def _titles(root: Path, relays: int, groups: int) -> tuple[list[str], Model]:
    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    devs = []
    for g in range(groups):
        with d.group(f"F{g}", f"Relay circuit {g}"):
            devs.extend(d.device(f"K{g}{i:02d}", "DEMO-RLY-2CO-24") for i in range(relays // groups))
    for a, b in itertools.pairwise(devs):
        for pin in ("A1", "A2"):
            fr.series(getattr(a.coil, pin), getattr(b.coil, pin), wire=("WH", 0.75))
    for pin in ("A1", "A2"):  # close the loop
        fr.series(getattr(devs[-1].coil, pin), getattr(devs[0].coil, pin), wire=("WH", 0.75))
    cover = root / "cover.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    model = built_once(d, fr.document("cabinet", cabinet, pages=CABINET_PAGES, cover=cover)).model
    return [page_title(model, p) for p in sorted(layout_of(model, Page).values(), key=lambda p: p.number)], model


@pytest.mark.parametrize(
    ("relays", "pages"),
    [(30, 1), (60, 2), (120, 4)],
)
def test_one_group_over_pages_prints_its_title_once_then_continued(tmp_path, relays, pages):
    titles, model = _titles(tmp_path, relays, 1)
    first = "Relay circuit 0"
    assert titles == [first] + [continued_heading(model, first)] * (pages - 1)


def test_three_groups_over_two_pages_name_each_group_on_its_first_page_in_authored_order(tmp_path):
    titles, model = _titles(tmp_path, 60, 3)
    assert titles == ["Relay circuit 0, Relay circuit 1", f"{continued_heading(model, 'Relay circuit 1')}, Relay circuit 2"]
