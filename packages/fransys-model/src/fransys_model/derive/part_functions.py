"""The functions every part declares, with their effective ratings (decision model-0165)."""

from fransys_model.derive.facade_reads import mpn_text
from fransys_model.derive.facts.rating_index import RatingSource, rating_source, template_operating
from fransys_model.derive.facts.roles import template_signals
from fransys_model.vocab.tables import function_templates, parts
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.templates import FunctionTemplate, Part

from .rows import PartFunctionRow


def _row(model: Model, part: Id[Part], mpn: str, template: FunctionTemplate | None, source: RatingSource | None) -> PartFunctionRow:
    kind = None if template is None else template.kind
    name = "" if template is None else template.name
    return PartFunctionRow(
        part=part,
        mpn=mpn,
        template=None if template is None else template.id,
        name=name,
        kind=kind,
        rating=None if source is None else source.rating,
        rating_from=None if source is None else source.rating_from,
        rating_origin=None if source is None else source.origin,
        operating=template_operating(model, None if template is None else template.id),
        signal=None if template is None else template_signals(model).get(template.id),
    )


def part_function_rows(model: Model) -> tuple[PartFunctionRow, ...]:
    """One row per function template of each part, a part with none gets one row; sorted.

    Reads the parts a model holds, built or not: no item is needed. The rating is
    the template's rating, else the part's.
    """
    by_part: dict[Id[Part], list[FunctionTemplate]] = {part: [] for part in parts(model)}
    for template in function_templates(model).values():
        by_part[template.part].append(template)
    rows = []
    for part_id, part in parts(model).items():
        own = rating_source(model, None, part_id)
        templates = sorted(by_part[part_id], key=lambda t: t.name)
        if not templates:
            rows.append(_row(model, part_id, mpn_text(part.mpn), None, own))
        rows.extend(_row(model, part_id, mpn_text(part.mpn), t, rating_source(model, t.id, part_id)) for t in templates)
    return tuple(sorted(rows, key=lambda r: (r.mpn, r.part, r.name)))
