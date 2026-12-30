"""The findings a pin source gives a revision: moved and new designations, and old names printed again.

Model-0281. `path` is the release folder the pins were read from, a value for the message.
"""

lazy from pathlib import Path

from fransys_model.derive.facts.unit_index import item_unit, unit_index
from fransys_model.vocab.codes import finding
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import items
lazy from fransys_model.kernel import AuthoringKey, Finding, Id, Model
lazy from fransys_model.vocab.core import Item, Unit

from .designation import printed_designation
from .designation_label import own_designation_or_none
from .instance_tag import dashed
from .numbering_moves import designation_moves
from .numbering_pins import pins
from .numbering_seed import instances, is_label
from .unit_relative_key import unit_relative_key
lazy from .rows_baseline import NumberingPins

NEW_IN_REVISION = "DESIGNATION_NEW_IN_REVISION"


def _subjects(model: Model, unit: Id[Unit]) -> dict[AuthoringKey, Id[Item] | Id[Unit]]:
    """Every item of `unit` and every instance directly inside it, by relative key."""
    found: dict[AuthoringKey, Id[Item] | Id[Unit]] = {unit_relative_key(model, item): item for item in unit_index(model).own_items.get(unit, ())}
    found.update(instances(model, unit))
    return found


def moved_findings(model: Model, unit: Id[Unit], source: NumberingPins, path: Path) -> list[Finding]:
    """`DESIGNATION_MOVED`: a pinned item or instance now prints a different own text."""
    moves = designation_moves(source, pins(model, unit))
    subjects = _subjects(model, unit)
    where = path / "baseline" / "numbering.json"
    return [
        finding(
            "DESIGNATION_MOVED",
            (subjects[move.key],),
            f"{ref(subjects[move.key])} was pinned to {move.old_text!r} in {where}, and now prints {move.new_text!r}",
            subject=ref(subjects[move.key]),
        )
        for move in moves
    ]


def _old_name_findings(model: Model, unit: Id[Unit], source: NumberingPins, path: Path) -> list[Finding]:
    """`DESIGNATION_OLD_NAME_TAKEN`: a released name, no label today, printed by a device its key does not pair."""
    old = {dashed(row.text): (row.text, getattr(row, "key", ())) for row in (*source.retired, *source.items) if not is_label(row.text)}
    inside = unit_index(model).items_of.get(unit, frozenset())
    printing = (item for item in items(model).values() if item.id in inside and own_designation_or_none(model, item) is not None)
    return [
        finding(
            "DESIGNATION_OLD_NAME_TAKEN",
            (item.id,),
            f"{ref(item.id)} prints {text!r}, which {path / 'baseline' / 'numbering.json'} released as the one name {old[text][0]!r}",
            subject=ref(item.id),
            value=repr(old[text][0]),
        )
        for item in printing
        if (text := printed_designation(model, item.id, unit=unit)) in old
        and (item_unit(model, item.id) != unit or unit_relative_key(model, item.id) != old[text][1])
    ]


def new_in_revision_findings(model: Model, unit: Id[Unit], source: NumberingPins, path: Path) -> list[Finding]:
    """What a build says of `unit`: each new floating item or instance, then each old name printed again."""
    known = {(row.key, row.scope, row.code) for row in source.items}
    subjects = _subjects(model, unit)
    new = [
        finding(
            NEW_IN_REVISION,
            (subjects[row.key],),
            f"{ref(subjects[row.key])} is new in this revision and takes {row.text!r}",
        )
        for row in pins(model, unit).items
        if not row.authored and (row.key, row.scope, row.code) not in known
    ]
    return [*new, *_old_name_findings(model, unit, source, path)]


def revision_findings(model: Model, unit: Id[Unit], source: NumberingPins, path: Path) -> list[Finding]:
    """What `source` says about `unit`'s revision: moved designations, then the build's findings."""
    return [
        *moved_findings(model, unit, source, path),
        *new_in_revision_findings(model, unit, source, path),
    ]


__all__ = ["moved_findings", "new_in_revision_findings", "revision_findings"]
