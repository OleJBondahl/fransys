"""The core vocabulary as a whole.

Every case here is about what the kinds do together: their fields against the DESIGN table,
their enums resolving at runtime, their normalisation surviving alias rewriting and loading,
"""

from typing import Any

import pytest

from fransys_model.kernel import (
    Id,
    SchemaError,
    make_id,
)
from fransys_model.vocab import ConductorKind
from fransys_model.vocab.connectivity import Conductor
from fransys_model.vocab.core import Terminal

# Field by field, without the `id`, `key` and `ext` every record has.

# Every reference in the vocabulary: (kind, field) -> the kind it names.

# Field -> the enum it is annotated with.


def _key_id(cls: type, *key: str) -> Id[Any]:
    return make_id(cls, key)


def _conductor(a: Any, b: Any) -> Conductor:
    return Conductor(
        id=_key_id(Conductor, "c"),
        key=("c",),
        a=a,
        b=b,
        kind=ConductorKind.WIRE,
        carrier=None,
    )


def test_a_conductor_refuses_the_same_port_at_both_ends() -> None:
    """Exactly two ends means two different ports."""
    port = _key_id(Terminal, "a")
    with pytest.raises(SchemaError, match="two different ports") as excinfo:
        _conductor(port, port)
    assert excinfo.value.record_id == _key_id(Conductor, "c")
