"""plc-channels.md's channel example takes channels 1 to 16 in IO-list order."""

import re
from importlib.resources import files

import fransys as fr

from fransys_model import derive

_SECTION = re.compile(r"## How channels are numbered\n(.*?)\n## ", re.DOTALL)
_BLOCK = re.compile(r"```python[^\n]*\n(.*?)```", re.DOTALL)


def _list(design: fr.Design) -> list[tuple[str, str | None]]:
    return [(r.pin, r.signal_name) for r in derive.plc_channel_rows(fr.build(design).model)]


def _worked_example() -> fr.Design:
    page = files("fransys").joinpath("guide/plc-channels.md").read_text(encoding="utf-8")
    section = _SECTION.search(page)
    assert section is not None
    scope: dict[str, object] = {}
    block = _BLOCK.search(section.group(1))
    assert block is not None
    exec(block.group(1), scope)  # noqa: S102 -- the guide's own example
    design = scope["d"]  # the block names its design d
    assert isinstance(design, fr.Design)
    return design


def test_the_guide_example_takes_channels_one_to_sixteen_in_io_list_order() -> None:
    named = {name: pin for pin, name in _list(_worked_example()) if name}
    assert named == {f"Sensor {n}": f"-A1:{n}" for n in range(1, 17)}
