"""Kernel checks: mutation-testing follow-up (decision 0022).

Targets `fransys_kernel.checks` directly -- never through `Draft`/`freeze()` --
so a walk order is exactly what the test built, not re-sorted underneath it. Kinds are
"""

import dataclasses
from typing import Any

from freeze_probes import Facet, Node, Owner, Single, owner_id

from fransys_kernel import Id, RefError, SchemaError, checks, make_id

# --- The alias-chain memo (checks.py:83) -------------------------------------------------


# --- `continue` -> `break` in record_problems (checks.py:112) ----------------------------


# --- The tie-break in Problem.sort_key (checks.py:35) ------------------------------------


# --- Every `Problem(...)` site pins stage/holder/path, checks.py side -------------------


def test_type_problems_problem_is_located_at_the_groups_first_id() -> None:
    """checks.py:100: `Problem(_SCHEMA, group[0].id, "", exc)`."""

    class NotARecord:
        key: Any = ("probe",)
        ext: Any = frozendict()

        def __init__(self, record_id: Id[Any]) -> None:
            self.id = record_id

    fake_id = Id(kind="b18_tp", value="3" * 32)
    bad, problems = checks.type_problems((("b18_tp", (NotARecord(record_id=fake_id),)),))

    assert bad == frozenset({"b18_tp"})
    (problem,) = problems
    assert problem.stage == checks._SCHEMA
    assert problem.holder == fake_id
    assert problem.path == ""


def test_record_problems_problem_is_located_at_the_records_id(thing_cls: type) -> None:
    """checks.py:117: `Problem(stage, record.id, path, error)`, the `SchemaError` branch."""
    bad = thing_cls(id=Id(kind="thing", value="5" * 32), key=("k",), name=123)

    problems, _references = checks.record_problems((bad,), frozenset())

    (problem,) = problems
    assert problem.stage == checks._SCHEMA
    assert problem.holder == bad.id
    assert problem.path == ""


# --- cardinality_problems and parent_cycle_problems: every Problem field and text pinned -------


def _facet(name: str, owner: str) -> Facet:
    return Facet(id=make_id(Facet, (name,)), key=(name,), subject=owner_id(owner))


def test_cardinality_problems_name_each_surplus_record_with_its_rule() -> None:
    """Singleton: all after the first; unique: each repeat of a subject; other kinds: none."""
    singles = tuple(Single(id=make_id(Single, (n,)), key=(n,)) for n in "abc")
    facets = (_facet("f1", "1"), _facet("f2", "1"), _facet("f3", "2"), _facet("f4", "1"))
    owners = (Owner(id=make_id(Owner, ("o",)), key=("o",)), Owner(id=make_id(Owner, ("p",)), key=("p",)))
    groups = (("freeze_single_probe", singles), ("freeze_unique_probe", facets), ("freeze_owner_probe", owners))
    problems = checks.cardinality_problems(groups)
    model_why = "at most one record of this kind is allowed in a model"
    subject_why = "at most one record of this kind is allowed per subject"
    expected = [
        (singles[1], "freeze_single_probe", model_why),
        (singles[2], "freeze_single_probe", model_why),
        (facets[1], "freeze_unique_probe", subject_why),
        (facets[3], "freeze_unique_probe", subject_why),
    ]
    assert len(problems) == len(expected)
    for problem, (rec, kind, why) in zip(problems, expected, strict=True):
        assert problem.stage == checks._CARDINALITY
        assert problem.holder == rec.id
        assert problem.path == ""
        assert isinstance(problem.error, SchemaError)
        assert (problem.error.kind, problem.error.record_id, str(problem.error)) == (kind, rec.id, why)


def test_parent_cycle_problems_name_members_by_key_and_sit_on_the_smallest_id() -> None:
    """One problem per cycle: stage, holder, path, message, field and target all exact."""
    a, b, c = (Node(id=make_id(Node, (n, "x")), key=(n, "x"), parent=None) for n in "abc")
    nodes = (dataclasses.replace(a, parent=b.id), dataclasses.replace(b, parent=c.id), dataclasses.replace(c, parent=a.id))
    (problem,) = checks.parent_cycle_problems(nodes, frozenset())
    holder = min(n.id for n in nodes)
    target = next(n.parent for n in nodes if n.id == holder)
    names = ", ".join(f"freeze_node_probe {n}/x" for n in "cab")  # the walk from `a` ends on `c`, whose parent `a` starts the loop
    why = f"the parent chain of {names} loops; set a parent for one of them that does not lead back to itself"
    assert (problem.stage, problem.holder, problem.path) == (checks._REFERENCE, holder, "parent")
    error = problem.error
    assert isinstance(error, RefError)
    assert (error.record_id, error.field, error.target, str(error)) == (holder, "parent", target, why)
