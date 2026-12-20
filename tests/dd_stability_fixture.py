"""Shared fixture of the shuffle and stability tests: an example-sized facade cabinet.

Seven groups on four pages, wired relay to relay across groups, so routes are cut and link markers stand on every page.
Imported by `test_dd_shuffle.py` and `test_dd_stability.py`.
"""

from typing import TYPE_CHECKING, Any

import fransys as fr
import fransys_parts
from _factory import folded
from _model_build_cover import cabinet_document, layout_trigger_document
from fransys_author.design import Design

from fransys_model.layout import Page, layout_of

if TYPE_CHECKING:
    from fransys_model.kernel import Model

PROJECT: dict[str, Any] = {
    "title": "Stability",
    "number": "P-1003",
    "customer": "Example Co",
    "revision": 1,
    "author": "OJB",
}

GROUPS = "ABCDEF"
CROWD = 8
FILL = 4  # filler relays per group: the cabinet then takes two pages and link markers stand
BRANCH_TAG = "KV"  # its coil's port id sorts before the PLC output's: an earlier branch (D9)


def _terminals_on(strip, group, port) -> list[Any]:
    """Two terminals of `group` on `strip`: the first wired to `port`, the second to the first (a pin takes two wires)."""
    first = strip.terminal("DEMO-TB-2.5-TWIN", "T", group=group).inner
    second = strip.terminal("DEMO-TB-2.5-TWIN", "T", group=group).inner
    return [(first, port), (second, first)]


def _fillers(d, location, group, t, order) -> list[Any]:
    """`FILL` relays in each group, each coil wired between two terminals of its group."""
    links = []
    for name in order:
        for n in range(FILL):
            coil = d.item("DEMO-RLY-2CO-24", designation=f"KF{name}{n + 1}", at=location, group=group[name]).fn("coil")
            links += [(t[name][2].inner, coil["A1"]), (t[name][0].inner, coil["A2"])]
    return links


def _within_capacity(links: list[Any], points: list[Any]) -> list[Any]:
    """`links` with each terminal point holding two wires (R1266): a later device pin chains to the one before it."""
    held: dict[Any, list[Any]] = {}
    out = []
    for first, second in links:
        point, device = (first, second) if first in points else (second, first) if second in points else (None, None)
        end = (first, second)
        if point is not None:
            landed = held.setdefault(point, [])
            if len(landed) >= 2:
                end = (device, landed[-1])
            landed.append(device)
        out.append(end)
    return out


def build(
    *,
    extra: str | None = None,
    reverse: bool = False,
    crowd: str | None = None,
    branch: str | None = None,
    terminal: str | None = None,
) -> Model:
    """The model of `build_result`, with the same options."""
    return build_result(extra=extra, reverse=reverse, crowd=crowd, branch=branch, terminal=terminal).model


@folded
def build_result(
    *,
    extra: str | None = None,
    reverse: bool = False,
    crowd: str | None = None,
    branch: str | None = None,
    terminal: str | None = None,
) -> fr.BuildResult:
    """The cabinet; `extra` adds one relay `KX` to that group; `reverse` authors it backwards.

    `crowd` adds `CROWD` relays `KY1`.. to that group, so the group overflows onto a second page
    and every later page is numbered one higher. `branch` adds one relay `KV` to that group,
    """
    parts = fransys_parts.load("demo_parts")
    d = Design(parts)
    d.project(**PROJECT)
    d.revision(1, date="2026-09-24", text="First issue", created="XX")
    c1 = d.location("C1", "Cabinet")
    order = GROUPS[::-1] if reverse else GROUPS
    group = {name: d.group(name, f"Group {name}") for name in order}
    plc_group = d.group("PLC", "PLC")
    strip = d.strip("X1", at=c1)
    q, k, t = {}, {}, {}
    for name in order:
        q[name] = d.item("DEMO-CTR-3P-24", designation=f"Q{name}", at=c1, group=group[name])
        k[name] = d.item("DEMO-RLY-2CO-24", designation=f"K{name}", at=c1, group=group[name])
        t[name] = [strip.terminal("DEMO-TB-2.5-TWIN", name, group=group[name]) for _ in range(3)]
    rack = d.item(None, designation="U1", at=c1, group=plc_group)
    do = d.item("DEMO-PLC-DO-2", designation="KE1", name="do", parent=rack, position=1, at=c1, group=plc_group)
    wire = d.wiring(colour="BU", cross_section="0.5")
    links = []
    for i, name in enumerate(GROUPS):
        coil, main, relay = q[name].fn("coil"), q[name].fn("main"), k[name].fn("co_1")
        links += [
            (t[name][0].inner, coil["A1"]),
            (main["2"], t[name][1].inner),
            (t[name][2].inner, k[name].fn("coil")["A1"]),
            (relay["14"], coil["A2"]),
        ]
        if i + 1 < len(GROUPS):
            links.append((k[name].fn("co_2")["24"], k[GROUPS[i + 1]].fn("coil")["A2"]))
        else:  # layout-0112: an unwired contact is not drawn
            links.append((k[name].fn("co_2")["24"], t[name][1].inner))
            links.append((q[name].fn("aux")["14"], t[name][1].inner))
            links.append((q[name].fn("aux")["13"], t[name][0].inner))
    links += _fillers(d, c1, group, t, order)
    links.append((do.fn("do_1")["1"], k["A"].fn("coil")["A1"]))
    links.append((k["A"].fn("coil")["A2"], t["A"][1].inner))
    if extra is not None:
        kx = d.item("DEMO-RLY-2CO-24", designation="KX", at=c1, group=group[extra])
        links += [
            (t[extra][2].inner, kx.fn("coil")["A1"]),
            (kx.fn("co_1")["14"], q[extra].fn("coil")["A2"]),
            (kx.fn("coil")["A2"], t[extra][1].inner),
        ]
    if branch is not None:
        kw = d.item("DEMO-RLY-2CO-24", designation=BRANCH_TAG, at=c1, group=group[branch])
        links.append((kw.fn("coil")["A1"], t["A"][2].inner))
        links.append((kw.fn("coil")["A2"], t[branch][1].inner))
    if terminal is not None:
        links += _terminals_on(strip, group[terminal], do.fn("do_1")["1"])
    if crowd is not None:
        for n in range(CROWD):
            ky = d.item("DEMO-RLY-2CO-24", designation=f"KY{n + 1}", at=c1, group=group[crowd])
            links.append((t[crowd][2].inner, ky.fn("coil")["A1"]))
            links.append((t[crowd][1].inner, ky.fn("coil")["A2"]))
    points = [port.inner for ts in t.values() for port in ts]
    for a, b in _within_capacity(links[::-1] if reverse else links, points):
        wire(a, b)
    return fr.build(parts, d.draft(), layout_trigger_document(), cabinet_document(c1))


def group_names(model: Model) -> dict[Any, Any]:
    return {id_: node.key[-1] for id_, node in model.tables["aspect_node"].items()}


def pages_of(model: Model) -> list[tuple[str, ...]]:
    names = group_names(model)
    pages = sorted(layout_of(model, Page).values(), key=lambda page: page.number)
    return [tuple(names[g.group] for g in page.groups) for page in pages]
