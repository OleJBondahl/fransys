"""Field case: a cable of two cores between two connectors whose pins are marked A2 and A10.
The bug: the connector list and the pin handles listed `A10` before `A2` (marking sorted by number only when all digits).
Fixed by model-0153: `marking_key` is the one marking order (amends model-0149)."""

import fransys as fr
import pytest

from fransys_model import derive

_PIN_ORDER = ["A2", "A10"]


@pytest.fixture(scope="module")
def built() -> tuple[fr.BuildResult, object]:
    d = fr.design("demo_parts", location="C1")
    j1 = d.device("X1", "DEMO-CONN-2P-LETTERED")
    j2 = d.device("X2", "DEMO-CONN-2P-LETTERED")
    cable = d.cable("W1", "DEMO-CBL-4G1.5", name="cable")
    for core, pin in enumerate(_PIN_ORDER, start=1):
        cable.core(core, getattr(j1.x1, pin), getattr(j2.x1, pin))
    return fr.build(d), j1


def test_the_connector_rows_list_a2_first(built) -> None:
    result, j1 = built
    (row,) = derive.connector_rows(result.model, j1.id)
    assert [pin.marking for pin in row.pins] == _PIN_ORDER


def test_the_pin_handles_the_drawing_is_authored_from_list_a2_first(built) -> None:
    _, j1 = built
    pins = [pin.name for pin in j1.x1.terminals]
    assert pins == _PIN_ORDER
