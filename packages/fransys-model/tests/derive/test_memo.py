"""`Memo` is a pure per-digest cache: no mutable table is reachable, and a raise is never held (invariant 1, R3821 C6)."""

import pytest

from fransys_model.derive import designation, order
from fransys_model.derive.facts import roles
from fransys_model.derive.memo import Memo
from fransys_model.kernel import Model


def _stub(digest: str) -> Model:
    """A model with no records and the given digest."""
    empty = frozendict()
    return Model(schema_version=1, tables=empty, aliases=empty, origins=empty, hashes=empty, digests=empty, digest=digest)


def test_interleaved_readers_of_one_digest_share_one_build_per_argument() -> None:
    """Two readers asking in turn for the same digest build each argument once."""
    calls: list[tuple[str, int, int]] = []

    @Memo
    def build(model: Model, n: int, *, k: int = 0) -> tuple[int, int]:
        calls.append((model.digest, n, k))
        return n, k

    first, twin = _stub("a"), _stub("a")
    assert [build(first, 1), build(twin, 2, k=3), build(twin, 1), build(first, 2, k=3)] == [(1, 0), (2, 3), (1, 0), (2, 3)]
    assert calls == [("a", 1, 0), ("a", 2, 3)]
    assert not any(isinstance(v, dict) for v in vars(build).values())
    assert not isinstance(build._tables(first), dict)


def test_a_raise_inside_build_stores_nothing() -> None:
    """A failed build is rebuilt on the next call, never held."""
    seen: list[int] = []

    @Memo
    def build(_model: Model, n: int) -> int:
        seen.append(n)
        if len(seen) == 1:
            raise ValueError(n)
        return n

    with pytest.raises(ValueError, match="1"):
        build(_stub("a"), 1)
    assert build(_stub("a"), 1) == 1
    assert seen == [1, 1]


def test_the_three_digest_caches_are_memos_not_filled_dicts() -> None:
    """`link_role`, `port_designation` and a function's order key read through a `Memo`; no `_link_roles`-style dict builder remains."""
    assert all(isinstance(site, Memo) for site in (roles._link_role, designation._port_designation, order._function_key))
    assert not [
        name for module, name in ((roles, "_link_roles"), (designation, "_port_designations"), (order, "_function_keys")) if hasattr(module, name)
    ]
