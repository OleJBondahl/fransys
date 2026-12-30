"""The house records of `[export]` and `[designation]`.

Exports are named, placed and written by the first; automatic designations start at a number
set by the second.
"""

from fransys_model.kernel import AuthoringKey, Id, Value, record

__all__ = ["CSV_QUOTINGS", "DesignationForm", "ExportForm"]

# The `csv` quoting modes `[export] csv_quoting` may name: `csv.QUOTE_<NAME>`.
CSV_QUOTINGS = ("minimal", "all", "nonnumeric", "none")


@record(kind="layout.designation", singleton=True)
class DesignationForm:
    """The `[designation]` table: the first number an automatic designation takes."""

    id: Id[DesignationForm]
    key: AuthoringKey
    number_start: int
    ext: frozendict[str, Value] = frozendict()


@record(kind="layout.export", singleton=True)
class ExportForm:
    """The `[export]` table: which reports are written, how files are named, placed and encoded.

    `csv_quoting` is the name of a `csv` quoting mode: minimal, all, nonnumeric or none.
    `hide_pe` leaves the PE rail off the drawing sheets (lists keep it).
    `device_caption` prints a device's authored description and rating under its designation.
    `page_svgs` writes one SVG per schematic page into `svg_dir`, its number after `page_sign`.
    `page_dxf` writes one DXF per schematic page into `dxf_dir`, named as the SVG.
    """

    id: Id[ExportForm]
    key: AuthoringKey
    reports: tuple[str, ...]
    name_join: str
    version_sign: str
    ref_sign: str
    data_dir: str
    data_suffixes: tuple[str, ...]
    page_svgs: bool
    svg_dir: str
    page_dxf: bool
    dxf_dir: str
    page_sign: str
    csv_delimiter: str
    csv_encoding: str
    csv_quoting: str
    csv_newline: str
    hide_pe: bool
    device_caption: bool
    ext: frozendict[str, Value] = frozendict()
