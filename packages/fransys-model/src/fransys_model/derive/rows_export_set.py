"""The row shape of `derive.export_set`: one export of a write (model-0283, model-0199).

It sits beside `rows.py`; a plain value: a kind, a name and the subject it is about.
"""

from typing import Any

from fransys_model.kernel import Id, value

__all__ = ["ExportRow"]


@value
class ExportRow:
    """One file a write makes, before it is placed in `data/`.

    - `export_kind`: `"bom"`, `"plc"`, `"wires"`, `"designations"`, `"cables"`, `"cores"`, `"nets"`,
      `"overview"`, `"terminals"`, `"connectors"`, `"wago"`, `"pdf"`, `"ring_out"`, `"page_svg"` or `"page_dxf"`; `extension` ends the name.
    - `subject`: the strip, board, rack, document or page id; `None` for a whole-model report.
    - `name`: `export_name` or `document_export_name`.
    - `key`: the `svg_keys` SVG key of a `"page_svg"` row; `None` otherwise.
    """

    export_kind: str
    extension: str
    subject: Id[Any] | None
    name: str
    key: str | None = None
