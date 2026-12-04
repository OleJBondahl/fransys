"""Trace of the Precious Plastic injection electric sheet for the Fransys rebuild.

Run: uvx --from pymupdf python -I make_trace.py <pdf> <out TRACE.md>

Every source element (device, terminal, mark, wire) is found in the PDF's vector
drawing; its source text is the PDF text inside its box, so nothing is typed by hand.
Exit 1 when a FRANSYS entry is missing or unknown, or a word lands in no or two boxes.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass

import pymupdf

TODO = "TODO(E4)"
HEADER = """# Trace: Precious Plastic injection electric schematic

Source: https://github.com/ONEARMY/precious-plastic-starterkit-machine
commit 44f2e4b64c36541779415e454bede6c179ef48dc, path
`3. Build the machines/2. Injection/Blueprints/11_injection electric schematics.pdf`.
Licence: CC BY-SA 4.0, Stichting One Army.

Regenerate: `uvx --from pymupdf python -I make_trace.py <pdf> TRACE.md` (this file is
generated; the `Fransys` column comes from the `FRANSYS` table in `make_trace.py`).
Places are PDF points on the A4 sheet. A wire end is the terminal, mark or device whose
box is nearest the path end. Two coloured paths drawn twice at the same place count once.
"""
ADDED = {
    "A01": "mains supply",
    "A02": "breaker",
    "A03": "interface terminal strip",
    "A04": "heater cables -W1 to -W4",
    "A05": "thermocouple cables -W5 and -W6",
}
OMITTED = {k: f"added by the Fransys design, not on the sheet: {v}" for k, v in ADDED.items()}
FRANSYS: dict[str, str] = {  # id -> Fransys call or designation, filled by E4
    "S01": "mains: -X0:L:1/-X0:N:1 (build.py:126-130) via -F1 (131-135) to -X1 (76), distributed on -X3 L and N runs (77-83)",
    "S02": '-S1 `u.device("S1", P.P_1801_1102)` (build.py:84)',
    "S03": '-A1 `u.device(f"A{n}", P.REX_C100FK02_V_AN)` in `zone()` (build.py:41, called at 95)',
    "T03.1": "-A1:1 (build.py:43), wire from -X3:N:2",
    "T03.2": "-A1:2 (build.py:44), wire from -X3:SW:1",
    "T03.3": "-A1:3: pin of the part, no wire on the sheet and none here",
    "T03.4": "-A1:4 (build.py:45), wire to -K1:3",
    "T03.5": "-A1:5 (build.py:46), wire to -K1:4",
    "T03.6": "-A1:6: pin of the part, no wire on the sheet and none here",
    "T03.7": "-A1:7: pin of the part, no wire on the sheet and none here",
    "T03.8": "-A1:8: pin of the part, no wire on the sheet and none here",
    "T03.9": "-A1:9 (build.py:50), wire to -X2:TC1-:1",
    "T03.10": "-A1:10 (build.py:49), wire to -X2:TC1+:1",
    "S04": '-A2 `u.device(f"A{n}", P.REX_C100FK02_V_AN)` in `zone()` (build.py:41, called at 100)',
    "T04.1": "-A2:1 (build.py:43), wire from -X3:N:3",
    "T04.2": "-A2:2 (build.py:44), wire from -X3:SW:2",
    "T04.3": "-A2:3: pin of the part, no wire on the sheet and none here",
    "T04.4": "-A2:4 (build.py:45), wire to -K2:3",
    "T04.5": "-A2:5 (build.py:46), wire to -K2:4",
    "T04.6": "-A2:6: pin of the part, no wire on the sheet and none here",
    "T04.7": "-A2:7: pin of the part, no wire on the sheet and none here",
    "T04.8": "-A2:8: pin of the part, no wire on the sheet and none here",
    "T04.9": "-A2:9 (build.py:50), wire to -X2:TC2-:1",
    "T04.10": "-A2:10 (build.py:49), wire to -X2:TC2+:1",
    "S05": '-K1 `u.device(f"K{n}", P.SSR_40DA)` in `zone()` (build.py:42)',
    "T05.IL": "-K1:3 (input +; sheet input left end): the sheet cannot tell + from -, wired by datasheet polarity 4->3",
    "T05.IR": "-K1:4 (input -; sheet input right end): 5->4 by datasheet polarity",
    "T05.OL": "-K1:1 (output, sheet output left end; port order by position, build.py:47)",
    "T05.OR": "-K1:2 (output, sheet output right end; build.py:48)",
    "S06": '-K2 `u.device(f"K{n}", P.SSR_40DA)` in `zone()` (build.py:42)',
    "T06.IL": "-K2:3 (input +; sheet input left end): the sheet cannot tell + from -, wired by datasheet polarity 4->3",
    "T06.IR": "-K2:4 (input -; sheet input right end): 5->4 by datasheet polarity",
    "T06.OL": "-K2:1 (output, sheet output left end; port order by position, build.py:47)",
    "T06.OR": "-K2:2 (output, sheet output right end; build.py:48)",
    "S07": '-E1, -E2, -E3 `d.device(f"E{heater_no}", P.a12022000ux0095)`, three in parallel (build.py:162), each on cable -W1, -W2, -W3 (build.py:163)',
    "M07.+": "-E1:1, -E2:1, -E3:1 (heater port 1, + side; cable core 1, build.py:164)",
    "M07.-": "-E1:2, -E2:2, -E3:2 (heater port 2; cable core 2, build.py:165)",
    "S08": '-B1 `d.device(f"B{n}", P.a18111600ux0387)` (build.py:166), cable -W5 (build.py:167)',
    "M08.+": "-B1:1 (TC port 1, + side by choice; cable -W5 core 1, build.py:168)",
    "M08.-": "-B1:2 (TC port 2; cable -W5 core 2, build.py:169)",
    "S09": "-E4, one heater in zone 2 (build.py:162), cable -W4 (build.py:163)",
    "M09.+": "-E4:1 (cable -W4 core 1, build.py:164)",
    "M09.-": "-E4:2 (cable -W4 core 2, build.py:165)",
    "S10": "-B2 (build.py:166), cable -W6 (build.py:167)",
    "M10.+": "-B2:1 (cable -W6 core 1, build.py:168)",
    "M10.-": "-B2:2 (cable -W6 core 2, build.py:169)",
    "W01": "-X3:N:3 -> -A2:1 (build.py:43); via X3: -X1:N:1 -> -X3:N:1 (83)",
    "W02": "-X3:N:2 -> -A1:1 (build.py:43); via X3: -X1:N:1 -> -X3:N:1 (83)",
    "W03": "-X3:N:5 -> -X2:HE2+:1 (93) -> cable -W4 core 1 -> -E4:1 (164); via X2 and X3",
    "W04": "-X3:N:4 -> -X2:HE1+:1 (92) -> cable -W1, -W2, -W3 core 1 -> -E1:1, -E2:1, -E3:1 (164), bridged run; via X2 and X3",
    "W05": "-A2:10 -> -X2:TC2+:1 (49) -> cable -W6 core 1 -> -B2:1 (168); via X2",
    "W06": "-A1:10 -> -X2:TC1+:1 (49) -> cable -W5 core 1 -> -B1:1 (168); via X2",
    "W07": "-A1:4 -> -K1:3 (build.py:45)",
    "W08": "-A2:4 -> -K2:3 (build.py:45)",
    "W09": "-X3:SW:3 -> -A2:2 (44); via X3: -S1:2 -> -X3:SW:1 (86)",
    "W10": "-X3:SW:2 -> -A1:2 (44); via X3: -S1:2 -> -X3:SW:1 (86)",
    "W11": "-A1:5 -> -K1:4 (build.py:46)",
    "W12": "-A2:5 -> -K2:4 (build.py:46)",
    "W13": "-X3:L:3 -> -K1:1 (47); via X3: -X1:L:1 -> -X3:L:1 (82)",
    "W14": "-X3:L:4 -> -K2:1 (47); via X3: -X1:L:1 -> -X3:L:1 (82)",
    "W15": "-A2:9 -> -X2:TC2-:1 (50) -> cable -W6 core 2 -> -B2:2 (169); via X2",
    "W16": "-A1:9 -> -X2:TC1-:1 (50) -> cable -W5 core 2 -> -B1:2 (169); via X2",
    "W17": "-K2:2 -> -X2:HE2-:1 (48) -> cable -W4 core 2 -> -E4:2 (165); via X2",
    "W18": "-K1:2 -> -X2:HE1-:1 (48) -> cable -W1, -W2, -W3 core 2 -> -E1:2, -E2:2, -E3:2 (165), bridged run; via X2",
    "W19": "-X3:L:2 -> -S1:1 (85); via X3: -X1:L:1 -> -X3:L:1 (82)",
    "A01": 'mains supply `d.ac_supply("mains", 230, up_l[1], n=up_n[1])` on the upstream strip -X0 (build.py:126-130); not on the sheet',
    "A02": "-F1 breaker 5SY6506-7 1P+N, wired -X0 -> -F1 -> -U1-X1 (build.py:131-135); not on the sheet",
    "A03": "interface strips -X1 (mains, build.py:75-76), -X2 (machine side, 88-91) and internal distribution -X3 (77-81); not on the sheet",
    "A04": 'heater cables -W1 to -W4 `d.cable(f"W{heater_no}", P.P_2x1_5_heater_lead, length_m=2)` (build.py:163); not on the sheet as cables',
    "A05": 'thermocouple cables -W5, -W6 `d.cable(f"W{4 + n}", P.P_2x0_5_thermocouple_lead, length_m=2)` (build.py:167); not on the sheet as cables',
}
Box = tuple[float, float, float, float]


@dataclass
class El:
    id: str
    kind: str  # device, terminal, mark, wire, added
    region: str
    box: Box | None
    parent: str = ""
    ends: tuple[str, str] = ("", "")
    colour: str = ""


def bb(d) -> Box:
    r = d["rect"]
    return (r.x0, r.y0, r.x1, r.y1)


def union(*boxes: Box) -> Box:
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def dist(box: Box, x: float, y: float) -> float:
    return max(box[0] - x, 0, x - box[2]) ** 2 + max(box[1] - y, 0, y - box[3]) ** 2


def centre(w) -> tuple[float, float]:
    return (w[0] + w[2]) / 2, (w[1] + w[3]) / 2


def words_in(words, box: Box) -> list:
    return [w for w in words if dist(box, *centre(w)) == 0]


def read_order(ws) -> str:
    """Words joined by line (y within 5 pt of the line's first word), then x."""
    lines: list[list] = []
    for w in sorted(ws, key=lambda w: centre(w)[1]):
        if lines and centre(w)[1] - centre(lines[-1][0])[1] < 5:
            lines[-1].append(w)
        else:
            lines.append([w])
    return " ".join(w[4] for line in lines for w in sorted(line, key=lambda w: w[0]))


def colour_name(c) -> str:
    return f"{'blue' if c[2] > c[0] else 'red'} #{''.join(f'{round(v * 255):02x}' for v in c)}"


def key(d) -> tuple:
    return tuple((i[0], *(round(v, 1) for p in i[1:] for v in p)) for i in d["items"])


def wire_paths(drs) -> tuple[list, int]:
    """Coloured stroked paths, duplicates dropped; also the raw count."""
    raw = [d for d in drs if d["type"] == "s" and max(d["color"]) - min(d["color"]) > 0.3]
    seen: dict = {}
    for d in raw:
        seen.setdefault(key(d), d)
    return list(seen.values()), len(raw)


def controllers(drs, words) -> list[El]:
    rects = [d for d in drs if d["type"] == "s" and d["items"][0][0] == "re"]
    bodies = [d for d in rects if d["rect"].width > 50]
    bodies = sorted((bb(d) for d in bodies), key=lambda b: b[0])
    pins = [bb(d) for d in rects]
    out = []
    for i, body in enumerate(bodies):
        side = "left" if i == 0 else "right"
        no = 3 + i
        txt = read_order(words_in(words, body))
        out.append(El(f"S{no:02d}", "device", f"{side} controller body", body))
        for col, edge, first in ((0, body[0], 1), (1, body[2], 6)):
            near = [p for p in pins if abs(p[2 - 2 * col] - edge) < 1 and body[1] <= p[1] < body[3]]
            for n, p in enumerate(sorted(near, key=lambda p: p[1]), first):
                out.append(
                    El(f"T{no:02d}.{n}", "terminal", f"{side} controller, pin {n}", p, f"S{no:02d}")
                )
        assert txt, "controller body without text"
    return out


def ssrs(drs) -> list[El]:
    out = []
    for i, d in enumerate(
        sorted((d for d in drs if len(d["items"]) == 18), key=lambda d: bb(d)[0])
    ):
        x0, y0, x1, y1 = bb(d)
        no, side, xm, t = 5 + i, ("left", "right")[i], (bb(d)[0] + bb(d)[2]) / 2, 2
        out.append(El(f"S{no:02d}", "device", f"{side} SSR relay", (x0, y0, x1, y1)))
        for code, name, box in (
            ("IL", "input, left end", (x0, y0 - t, xm, y0 + t)),
            ("IR", "input, right end", (xm, y0 - t, x1, y0 + t)),
            ("OL", "output, left end", (x0, y1 - t, xm, y1 + t)),
            ("OR", "output, right end", (xm, y1 - t, x1, y1 + t)),
        ):
            out.append(
                El(f"T{no:02d}.{code}", "terminal", f"{side} SSR, {name}", box, f"S{no:02d}")
            )
    return out


def clusters(drs) -> list[list]:
    """Short dark strokes on the heating/thermocouple line, grouped left to right."""
    st = [d for d in drs if d["type"] == "s" and len(d["items"]) == 1 and d["items"][0][0] == "l"]
    st = sorted(
        (d for d in st if 690 < d["rect"].y0 < 705 and d["rect"].height < 8),
        key=lambda d: d["rect"].x0,
    )
    groups: list[list] = []
    for d in st:
        if groups and d["rect"].x0 - max(g["rect"].x1 for g in groups[-1]) < 10:
            groups[-1].append(d)
        else:
            groups.append([d])
    return groups


def symbols(drs, groups, words) -> list[El]:
    """One device per line cluster: the line, its mark halves and the symbol under it."""
    out = []
    below = [d for d in drs if d["rect"].y0 > 730 and d["type"] in ("s", "f")]
    for i, g in enumerate(groups):
        no = 7 + i
        gx0, gx1 = min(bb(d)[0] for d in g), max(bb(d)[2] for d in g)
        sym = [bb(d) for d in below if gx0 <= (d["rect"].x0 + d["rect"].x1) / 2 <= gx1]
        label = [w for w in words if 705 < w[1] < 735 and gx0 - 10 < centre(w)[0] < gx1 + 10]
        out.append(
            El(f"S{no:02d}", "device", "symbol and label", union(*sym, *(w[:4] for w in label)))
        )
        main = max(g, key=lambda d: d["rect"].width)
        vert = next(d for d in g if d["rect"].width == 0)
        xm, y0, y1 = (main["rect"].x0 + main["rect"].x1) / 2, vert["rect"].y0, vert["rect"].y1
        for sign, box in (("+", (gx0, y0, xm, y1)), ("-", (xm, y0, gx1, y1))):
            half = "left" if sign == "+" else "right"
            out.append(
                El(
                    f"M{no:02d}.{sign}",
                    "mark",
                    f"{half} half of line, {sign} mark",
                    box,
                    f"S{no:02d}",
                )
            )
    return out


def devices_top(drs) -> list[El]:
    power = next(bb(d) for d in drs if d["type"] == "fs")
    sw = next(bb(d) for d in drs if len(d["items"]) == 4 and d["items"][0][0] == "c")
    return [
        El("S01", "device", "top centre, power box", power),
        El("S02", "device", "below power box, centre, switch", sw),
    ]


def wires(drs, els: list[El]) -> list[El]:
    paths, _ = wire_paths(drs)
    parents = {e.parent for e in els}
    cand = [e for e in els if e.kind in ("terminal", "mark") or e.id not in parents]
    out = []
    for n, d in enumerate(paths, 1):
        ends = []
        for p in (d["items"][0][1], d["items"][-1][-1]):
            near = min(cand, key=lambda e: dist(e.box, p.x, p.y))
            if dist(near.box, p.x, p.y) > 2.5**2:
                sys.exit(f"wire end {p} matches no element (nearest {near.id})")
            ends.append(near.id)
        out.append(
            El(
                f"W{n:02d}",
                "wire",
                f"path {ends[0]} to {ends[1]}",
                bb(d),
                "",
                (ends[0], ends[1]),
                colour_name(d["color"]),
            )
        )
    return out


def build_elements(page) -> dict[str, El]:
    drs, words = page.get_drawings(), page.get_text("words")
    els = devices_top(drs) + controllers(drs, words) + ssrs(drs)
    els += symbols(drs, clusters(drs), words)
    els += wires(drs, els)
    els += [El(k, "added", "not on the sheet", None) for k in ADDED]
    return {e.id: e for e in els}


def mark_text(e: El, drs) -> str:
    vert = [d for d in drs if d["rect"].width == 0 and 690 < d["rect"].y0 < 705]
    plus = any(e.box[0] - 1 <= d["rect"].x0 <= e.box[2] + 1 for d in vert)
    return f'"{"+" if plus else "-"}" (vector glyph, no PDF text)'


def end_label(e: El, words) -> str:
    txt = read_order(words_in(words, e.box))
    return f'{e.id} "{txt}"' if txt else e.id


def source_text(e: El, words, els, drs) -> str:
    if e.kind == "added":
        return ""
    if e.kind == "wire":
        a, b = (end_label(els[x], words) for x in e.ends)
        return f"{e.colour}: {a} -> {b}"
    if e.kind == "mark":
        return mark_text(e, drs)
    return read_order(words_in(words, e.box))


def check(els: dict[str, El], words) -> list[str]:
    errs = [f"no FRANSYS entry: {i}" for i in els if i not in FRANSYS]
    errs += [f"FRANSYS key not in ELEMENTS: {k}" for k in FRANSYS if k not in els]
    errs += [f"OMITTED key not in ELEMENTS: {k}" for k in OMITTED if k not in els]
    boxed = [e for e in els.values() if e.kind in ("device", "terminal", "mark")]
    for w in words:
        n = sum(dist(e.box, *centre(w)) == 0 for e in boxed)
        if n != 1:
            errs.append(f"word {w[4]!r} at {w[:4]} lands in {n} boxes")
    return errs


def counts(els: dict[str, El], drs, words) -> tuple[str, bool]:
    """Source counts are read off the drawing, independent of the trace rows."""
    paths, raw = wire_paths(drs)
    groups = clusters(drs)
    rects = [d for d in drs if d["type"] == "s" and d["items"][0][0] == "re"]
    bodies = sum(d["rect"].width > 50 for d in rects)
    ssr = sum(1 for d in drs if len(d["items"]) == 18)
    switch = sum(1 for d in drs if len(d["items"]) == 4 and d["items"][0][0] == "c")
    power = sum(1 for d in drs if d["type"] == "fs")
    src = {
        "device": power + switch + bodies + ssr + len(groups),
        "terminal": len(rects) - bodies + 4 * ssr,
        "mark": 2 * len(groups),
        "wire": len(paths),
    }
    rows = {k: sum(e.kind == k for e in els.values()) for k in src}
    lines = ["| kind | source elements | trace rows |", "|---|---|---|"]
    lines += [f"| {k} | {src[k]} | {rows[k]} |" for k in src]
    lines += [f"| text labels (words) | {len(words)} | each in exactly one box |"]
    lines += [f"| added (not from source) | 0 | {sum(e.kind == 'added' for e in els.values())} |"]
    note = f"\n{raw} coloured paths in the PDF, {raw - len(paths)} drawn twice and merged.\n"
    return "\n".join(lines) + note, src == rows


def render(els: dict[str, El], words, drs) -> tuple[str, bool]:
    out = [HEADER, "| id | kind | place | source text | Fransys |", "|---|---|---|---|---|"]
    for e in els.values():
        b = ", ".join(f"{v:.1f}" for v in e.box) if e.box else ""
        place = f"pt: {b}; {e.region}" if b else e.region
        out.append(
            f"| {e.id} | {e.kind} | {place} | {source_text(e, words, els, drs)} | {FRANSYS[e.id]} |"
        )
    table, equal = counts(els, drs, words)
    out += ["", "## Counts", "", table, "## Elements left out", "", "| id | reason |", "|---|---|"]
    out += [f"| {k} | {v} |" for k, v in OMITTED.items()]
    out += [
        "",
        "## Cables (not on the sheet as cables)",
        "",
        (
            "The sheet draws the heater and thermocouple leads as single wires. Here each lead is a "
            "2-core cable: core 1 lands on pin 1 of its device, core 2 on pin 2. Heater cables -W1 to "
            "-W4 (A04, part P_2x1_5_heater_lead, one per heater). Thermocouple cables -W5 and -W6 "
            "(A05, part P_2x0_5_thermocouple_lead). The parts are generic 2-core leads with no maker "
            "datasheet."
        ),
    ]
    return "\n".join(out) + "\n", equal


def main(pdf: str, dest: str) -> int:
    page = pymupdf.open(pdf)[0]
    els, words = build_elements(page), page.get_text("words")
    errs = check(els, words)
    text, equal = render(els, words, page.get_drawings()) if not errs else ("", True)
    errs += [] if equal else ["source element counts differ from trace rows"]
    if errs:
        print("\n".join(errs), file=sys.stderr)
        return 1
    with open(dest, "w") as f:
        f.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
