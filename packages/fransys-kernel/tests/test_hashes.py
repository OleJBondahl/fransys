"""Tests: record hashes, namespace digests and the model digest.

Each expected hash is `hashlib` over a JSON literal written by hand here, so the code under
test is never checked against itself.
"""

import hashlib

import pytest
from canon_probes import make_owner

from fransys_kernel import Id, SchemaError, schema
from fransys_kernel.hashes import namespace_digests, record_hashes

_ONE = "canon_owner_probe:" + "1" * 32


def test_a_lone_surrogate_in_a_record_does_not_break_hashing() -> None:
    """The bytes are encoded with `surrogatepass`, so a stray surrogate hashes, not raises."""
    hashed = record_hashes([make_owner("1", ext=frozendict({"x": "\ud800"}))])
    assert [len(found) for found in hashed.values()] == [64]


def test_a_batch_hashes_as_single_calls_do_and_resolves_each_class_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fails on a hash that depends on its batch, or on a memo per record."""
    one, two = make_owner("1"), make_owner("2")
    alone = {**record_hashes([one]), **record_hashes([two])}
    resolved, field_info = [], schema.field_info
    monkeypatch.setattr(schema, "field_info", lambda cls: resolved.append(cls) or field_info(cls))
    assert record_hashes([one, two]) == alone
    assert type(one) in resolved
    assert len(resolved) == len(set(resolved))


def test_a_hash_in_an_unregistered_namespace_is_a_schema_error_not_a_key_error() -> None:
    """`evolve` calls `namespace_digests` with its own map, so the contract is a `ModelError`."""
    with pytest.raises(SchemaError, match="namespace 'nowhere', which is not registered") as excinfo:
        namespace_digests(frozendict({Id(kind="nowhere.x", value="1"): "aa"}), 1)
    assert excinfo.value.kind == "nowhere.x"


def test_namespace_digests_are_sha256_over_the_compact_records_and_schema_literal() -> None:
    """Fails on a changed key, a non-compact write or a dropped schema version, empty namespaces included."""
    digests = namespace_digests(frozendict({Id(kind="canon_owner_probe", value="1" * 32): "aa"}), 7)
    literal = '{"records":[["' + _ONE + '","aa"]],"schema_version":7}'
    empty = '{"records":[],"schema_version":7}'
    assert digests == {
        "core": hashlib.sha256(literal.encode()).hexdigest(),
        "facet": hashlib.sha256(empty.encode()).hexdigest(),
        "layout": hashlib.sha256(empty.encode()).hexdigest(),
    }
