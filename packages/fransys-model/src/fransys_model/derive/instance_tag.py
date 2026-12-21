"""A unit instance's tag, and what a container prints for an item inside it.

Reached as `fransys_model.derive.instance_tag.<name>`, not re-exported from `derive/__init__.py`.
"""

lazy from collections.abc import Iterable, Sequence

from fransys_model.derive.facts.units import (
    enclosing_boards,
    is_sole_unit_root,
    unit_items,
    unit_own_roots,
)
from fransys_model.derive.indexes import build_indexes
from fransys_model.derive.lookups import unit_chain
from fransys_model.refdef import Aspect, Issue, IssueCode, parse
from fransys_model.vocab.designation_scheme import DESIGNATION_SCHEME, SCHEME
from fransys_model.vocab.facets.assigned_unit_tag import AssignedUnitTagFacet
from fransys_model.vocab.tables import facets_of
from fransys_model.vocab.tables import units as units_table
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Item, Unit


def unit_tag(model: Model, unit: Id[Unit]) -> str | None:
    """The instance's own tag: the written one, else the numbering pass's, else `None`."""
    record = units_table(model)[unit]
    if record.tag is not None:
        return record.tag.text
    assigned = facets_of(model, AssignedUnitTagFacet)
    for facet in build_indexes(model).facets_by_subject.get(unit, ()):
        if facet in assigned:
            return assigned[facet].level.text
    return None


def dashed(text: str) -> str:
    """The printed form of a designation: its text behind the dash (`-U3`, `-Q11`)."""
    return DESIGNATION_SCHEME.signed(Aspect.PRODUCT, text)


_REFUSED = {IssueCode.LOWER_CASE, IssueCode.WHITESPACE, IssueCode.BAD_LABEL}


def _fix(tag: str, stray: list[str], issues: tuple[Issue, ...], fixed: str) -> str:
    """What the author does to `tag` to make it an IEC 81346 label, in refdef's words."""
    if stray:
        return "remove " + " and ".join("the space" if c == " " else repr(c) for c in stray)
    if IssueCode.LOWER_CASE in {i.code for i in issues}:
        return f"write {fixed}"
    if tag != tag.upper():
        return "use capital letters"
    return next(i.message for i in issues if i.code in _REFUSED)


def label_refusal(tag: str, call: str, aspect: Aspect) -> str | None:
    """Why a bare `tag` given to `call` is no IEC 81346 label of `aspect`, naming the fix; `None` when it is one."""
    if not tag or tag[0] in SCHEME.sign_characters():
        return f"write {tag[1:] or '<tag>'}; {call}() adds the {DESIGNATION_SCHEME.sign(aspect)}"
    parsed = parse(DESIGNATION_SCHEME.sign(aspect) + tag, bare=aspect)
    stray = list(dict.fromkeys(c for c in tag if not c.isalnum()))
    codes = {i.code for i in parsed.issues}
    strict = aspect is Aspect.PRODUCT and (tag != tag.upper() or (IssueCode.FREE_LABEL in codes and stray))
    if "-" in tag:
        fix = "write the levels apart, for example -A1-K1"
    elif codes & _REFUSED or strict:
        fix = _fix(tag, stray, parsed.issues, str(parsed.value)[1:])
    else:
        return None
    return f"{call}() tag {tag!r} is not an IEC 81346 label: {fix}"


def instance_name(tags: Iterable[str]) -> str:
    """How a listing names an instance: `-U3`, nested `-U1-U3`."""
    sign = DESIGNATION_SCHEME.sign(Aspect.PRODUCT)
    return DESIGNATION_SCHEME.join((sign, tag) for tag in tags)


def below[T](owners: Sequence[T], through: T | None) -> Sequence[T]:
    """`owners` (outermost first) after `through`; all of them when `through` is not among them."""
    if through is None or through not in owners:
        return owners
    return owners[owners.index(through) + 1 :]


def instance_tags(model: Model, item_unit: Id[Unit], view: Id[Unit] | None) -> tuple[str, ...]:
    """Tags of the instances from `view` (exclusive) down to `item_unit`, outermost first."""
    chain = tuple(unit_chain(model, item_unit))[::-1]
    if not chain or unit_tag(model, unit_chain(model, item_unit)[0]) is None:
        return ()
    tags = (unit_tag(model, unit) for unit in below(chain, view))
    return tuple(tag for tag in tags if tag is not None)


def unit_system_designation(model: Model, unit: Id[Unit]) -> str | None:
    """The unit named from the system level, tags joined (`-R1-A2`); `None` when untagged."""
    tags = instance_tags(model, unit, None)
    return instance_name(tags) if tags else None


def stands_for_instance(model: Model, item: Id[Item]) -> bool:
    """Whether `item` is the sole board root of its unit: the instance tag names it."""
    return is_sole_unit_root(model, item) and item in enclosing_boards(model, item)


def unit_root(model: Model, item: Id[Item], unit: Id[Unit]) -> Id[Item] | None:
    """`unit`'s sole root when `item` is below it, else `None` (its document drops it)."""
    if item not in unit_items(model, unit):
        return None
    roots = unit_own_roots(model, unit)
    root = roots[0] if len(roots) == 1 else None
    return None if root == item else root
