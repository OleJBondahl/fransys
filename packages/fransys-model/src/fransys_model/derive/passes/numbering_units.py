"""Unit-instance tag checks, and the number sets the item numbering shares."""

lazy from collections.abc import Collection

from fransys_model.derive.facts.unit_index import unit_index
from fransys_model.derive.instance_tag import unit_tag
from fransys_model.refdef import Aspect, Level, coded_split
from fransys_model.vocab.codes import finding
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import units as units_table
lazy from fransys_model.kernel import Finding, Id, Model
lazy from fransys_model.vocab.core import Unit


def product_levels(texts: Collection[str]) -> set[Level]:
    """The product `Level` of each text shaped like a code; any other text takes no number."""
    splits = (coded_split(text) for text in texts)
    return {Level(Aspect.PRODUCT, letters, int(digits)) for letters, digits in filter(None, splits) if letters.upper() == letters}


def instance_tags_in(model: Model, parent: Id[Unit] | None) -> set[str]:
    """The tags, written or assigned, of the instances directly inside `parent`."""
    siblings = unit_index(model).child_units.get(parent, ())
    return {tag for unit in siblings if (tag := unit_tag(model, unit)) is not None}


def unit_tag_duplicates(model: Model, code: str) -> list[Finding]:
    """One finding per instance whose tag another instance under the same parent also has."""
    groups: dict[tuple[Id[Unit] | None, str], list[Unit]] = {}
    for unit in units_table(model).values():
        if (tag := unit_tag(model, unit.id)) is not None:
            groups.setdefault((unit.parent, tag), []).append(unit)
    return [
        finding(
            code,
            (unit.id,),
            f"unit instance {ref(unit)} has the tag {tag!r}, which another instance under the same parent has too",
        )
        for (_, tag), same in groups.items()
        if len(same) > 1
        for unit in same
    ]
