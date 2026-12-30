"""The one map from a core `Finding` to the kernel's (P6.1 D; DRAWING-VALUE reads it too).

The code's severity and fix come from `fransys_el.FINDING_CODES` and `fransys_layout.FINDING_CODES`;
the core carries only text.
"""

import re
from typing import TYPE_CHECKING, cast

from fransys_layout import FINDING_CODES as LAYOUT_CODES
from fransys_model.kernel import CodeBook
lazy from fransys_model.derive import conductor_cables, finding_where, item_designation, page_document, pdf_page, tag_text, unit_label
lazy from fransys_model.kernel import Finding as KernelFinding

from .codes import FINDING_CODES
from .placement_groups import shared_names
from .placement_kit import refuse
from .placement_nets import net_ports
from .write_ids import id_texts

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from fransys_layout.core import Finding as CoreFinding
    from fransys_model.kernel import Id, Model
    from fransys_model.layout import Page
    from fransys_model.vocab import Function, Item

__all__ = ["kernel_findings"]

_BY_CODE = CodeBook(*LAYOUT_CODES, *FINDING_CODES)


def _subjects(known: Mapping[str, Id[object]], text: str | None) -> tuple[tuple[Id[object], ...], tuple[str, ...]]:
    """The records a core subject names, and the tokens that name none.

    A block or pair text may name no record at all (a band, a column); only a text that names
    some and not others has a token worth telling the reader about.
    """
    if not text:
        return (), ()
    tokens = [token.strip() for token in text.split(",")]
    heads = [token.partition(".")[0] for token in tokens]
    mapped = tuple(known[h] for h in heads if h in known)
    return mapped, tuple(t for t, h in zip(tokens, heads, strict=True) if mapped and h not in known)


def _names(model: Model, symbols: Mapping[str, Id[object]]) -> dict[str, str]:
    """The designation or label of each core symbol key, unit id and shared group text: a key is internal."""
    functions = model.tables.get("function", {})
    names = {
        k: tag_text(model, cast("Id[Function]", f)) if f in functions else item_designation(model, cast("Id[Item]", f)) for k, f in symbols.items()
    }
    names |= {c.value: item_designation(model, c) for c in conductor_cables(model).values()}
    return names | shared_names(model) | {u.value: unit_label(model, u) for u in model.tables.get("unit", {})}


def _named(names: Mapping[str, str], text: str) -> str:
    """`text` with each core key it prints replaced by its name."""
    if not names:
        return text
    return re.compile("|".join(re.escape(k) for k in names)).sub(lambda m: names[m.group()], text)


def _sheet(model: Model, pages: Mapping[int, Page], found: CoreFinding, number: int) -> int:
    """The sheet number the PDF prints for core page `number`."""
    page = pages.get(number) or refuse(f"finding {found.code} on page {number}", "pass the written layout's pages: it has no sheet number")
    return pdf_page(model, page_document(model, page), page)


def _unit_label(names: Mapping[str, str], code: str, unit: str | None) -> str | None:
    """The set's label; None is the root set, an unknown unit is refused."""
    return None if unit is None else names.get(unit) or refuse(f"finding {code} in unit {unit}", "name the unit: it is not a model unit")


def _located(model: Model, pages: Mapping[int, Page], names: Mapping[str, str], found: CoreFinding, text: str) -> str:
    """`text` after where `found` stands: the sheet number the PDF prints (`derive.pdf_page`), its set, row and devices by name."""
    if found.page is None:
        return text
    unit = _unit_label(names, found.code, found.unit)
    where = finding_where(_sheet(model, pages, found, found.page), unit, found.row, (names[d] for d in found.devices))
    return f"{where}: {text}"


def _message(text: str, unmapped: tuple[str, ...]) -> str:
    return f"{text} (subject not a model record: {', '.join(unmapped)})" if unmapped else text


def kernel_findings(
    model: Model, findings: Iterable[CoreFinding], symbols: Mapping[str, Id[object]], pages: Mapping[int, Page]
) -> tuple[KernelFinding, ...]:
    """One kernel `Finding` per core finding, in order; an unregistered code is refused.

    `symbols` maps a core symbol id to its function; `pages` (core number to `Page`) gives a row finding its PDF page number.
    """
    known = {**net_ports(model), **id_texts(model), **symbols}
    names = _names(model, symbols)
    out = []
    for found in findings:
        info = _BY_CODE.get(found.code)
        if info is None:
            refuse(
                f"finding code {found.code}",
                "register the code in fransys_el.FINDING_CODES before the core emits it",
            )
        subjects, unmapped = _subjects(known, found.subject)
        out.append(
            info.finding(
                subjects, _message(_located(model, pages, names, found, _named(names, found.text)), unmapped)
            )  # the code is registry-checked above
        )
    return tuple(out)
