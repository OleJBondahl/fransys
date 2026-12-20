"""Wire rows: the default table (colours only) and a scope's table; the rows are `fransys_model`'s."""

from typing import TYPE_CHECKING, Final
lazy from decimal import Decimal

from fransys_author.errors import AuthorError
from fransys_author.surface._wire import _colour, _cross_section
from fransys_model.elecdef import Colour
from fransys_model.kernel import make_id
from fransys_model.vocab import RowSpec, WiringRow, WiringTable

if TYPE_CHECKING:
    from collections.abc import Mapping

_TUPLE_LEN = 2


DC_SUPPLY: Final = WiringRow.DC_SUPPLY
DC_GROUND: Final = WiringRow.DC_GROUND
DC_CONTROL: Final = WiringRow.DC_CONTROL
DC_SIGNAL: Final = WiringRow.DC_SIGNAL
AC_L1: Final = WiringRow.AC_L1
AC_L2: Final = WiringRow.AC_L2
AC_L3: Final = WiringRow.AC_L3
AC_N: Final = WiringRow.AC_N
AC_CONTROL: Final = WiringRow.AC_CONTROL

type RowValue = str | tuple[str, float | str | Decimal]
type Spec = tuple[str, Decimal | None]

# Colours only: the size is the call's, else the pass's 0.5 on a control wire (WM1, designer R4591).
DEFAULT_ROWS: Final[Mapping[WiringRow, Spec]] = {
    DC_SUPPLY: (Colour.RD.name, None),
    DC_GROUND: (Colour.BK.name, None),
    WiringRow.PE: (Colour.GNYE.name, None),
    AC_L1: (Colour.BN.name, None),
    AC_L2: (Colour.BK.name, None),
    AC_L3: (Colour.GY.name, None),
    AC_N: (Colour.BU.name, None),
    **dict.fromkeys((DC_CONTROL, AC_CONTROL, DC_SIGNAL, WiringRow.OTHER), (Colour.WH.name, None)),
}


def _spec(row: object, value: object) -> Spec:
    if not isinstance(row, WiringRow):
        msg = f"a wiring row is fr.DC_SUPPLY, fr.AC_L1 or another row name, not {row!r}"
        raise AuthorError(msg)
    if isinstance(value, int | float | Decimal) and not isinstance(value, bool):
        msg = f'row {row} value {value} is a bare number, a size; give (colour, size) such as ("BK", {value})'
        raise AuthorError(msg)
    if isinstance(value, tuple) and len(value) == _TUPLE_LEN:
        return _colour(value[0]), _cross_section(value[1])
    return _colour(value), None


def table(rows: Mapping[WiringRow, RowValue] | None, under: Mapping[WiringRow, Spec]) -> dict[WiringRow, Spec]:
    """`rows` read and laid over `under`: a row's value is a colour, or a colour and a size."""
    found = dict(under)
    found.update({row: _spec(row, value) for row, value in (rows or {}).items()})
    return found


def wiring_table(rows: Mapping[WiringRow, Spec]) -> WiringTable:
    """The design's table `rows` as its one model record, which `derive.wire_marking` reads (R5676)."""
    specs = frozendict({row.value: RowSpec(colour=colour, cross_section_mm2=size) for row, (colour, size) in rows.items()})
    return WiringTable(id=make_id(WiringTable, ("wiring_table",)), key=("wiring_table",), rows=specs)
