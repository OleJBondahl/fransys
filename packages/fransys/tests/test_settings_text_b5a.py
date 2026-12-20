"""A consumer's `[words]` spare word reaches the printed text (SO2)."""

lazy from pathlib import Path

import pytest

from fransys_model.derive.facts.house_settings import word
from fransys_model.derive.open_core_ends import open_core_text
from fransys_model.derive.rows_cores import OpenCoreRow
from fransys_model.kernel import make_id
from fransys_model.vocab.core import Item

from ._settings_text_builds import consumer_file, skid_model

pytestmark = pytest.mark.wp("facade")


def test_the_spare_word_is_the_consumers(tmp_path: Path) -> None:
    ours = skid_model()
    model = skid_model(consumer_file(tmp_path, '[words]\nspare = "free"\n'))
    cable = make_id(Item, ("w", "1"))
    row = OpenCoreRow(
        cable=cable,
        cable_designation="-W1",
        index=3,
        colour="GY",
        at=None,
        at_designation="",
        spare=True,
    )
    assert open_core_text(word(ours, "spare"), row) == "3 GY spare"
    assert open_core_text(word(model, "spare"), row) == "3 GY free"
