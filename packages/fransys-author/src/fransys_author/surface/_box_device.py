"""The device `d.device("E1", None, external=True, terminals=(...))` returns: its pins are attributes."""

from typing import TYPE_CHECKING, Any, override

from fransys_author.surface._device import Device
from fransys_author.surface._handles import Terminal


class BoxDevice(Device[Any, Terminal]):
    """A device with no part: `ext.U` is its pin `U`, `ext[1]` its pin `1`.

    Exists for the type checker only: at run time `Device` does the work.
    """

    if TYPE_CHECKING:

        @override
        def __getitem__(self, m: int) -> Terminal: ...
