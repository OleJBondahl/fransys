"""Layout layer: `layout.*` kinds between `vocab` and `derive` (layout-namespace.md, decision 0009).

The records only; the engines that read and write them live outside this repo. Rules
for every kind here: it may reference `core` and `facet` ids and nothing references it
back; an authored kind (hint, rule parameter) has no coordinate or page-number field; a
derived kind (page, placement, route) is written only by a pass and carries
`produced_by`. A new kind goes into `AUTHORED_KINDS`, `DERIVED_KINDS`,
or `LIBRARY_KINDS`, which is what the tests go by.
"""

from .enums import (
    ConnectorView,
    MarkerSide,
    Orientation,
    PageRole,
    PlacementView,
    SheetKind,
    Shown,
    Side,
    StarKind,
)
from .formats import (
    Profile,
    SheetFormat,
    default_profile,
)
from .hints import (
    ConnectorViewHint,
    GroupSheet,
    ItemOrder,
    OrderHint,
    SymbolChoice,
)
from .house_builders import HOUSE_TABLES, front_pages_records, house_records
from .house_export import CSV_QUOTINGS, DesignationForm, ExportForm
from .house_lists import Lists
from .house_text import (
    FrameForm,
    HouseProfile,
    ReferenceText,
    RevisionForm,
    RevisionTableForm,
    StubText,
    TitleBlockForm,
    WireLabelText,
    WiringForm,
    Words,
)
from .kinds import (
    AUTHORED_KINDS,
    DERIVED_KINDS,
    HOUSE_TEXT_KINDS,
    LIBRARY_KINDS,
    SHEET_KINDS,
)
from .library import DrawingLibrary
from .membership import FrameCell, Membership
from .overview_ref import BoxKey, OverviewMode, OverviewRef, OverviewRefKind
from .page_slices import page_slice
from .paper import PaperChoice, paper_choice, sheet_format_record
from .results import (
    POWER_SLOT,
    DrawingSet,
    LinkMarker,
    MarkerPair,
    Page,
    PageGroup,
    PowerSymbol,
)
from .sheets import LayoutSheet
from .tables import (
    layout_of,
    profile_of,
    sheet_for,
    sheet_format_of,
    tuning_of,
)

__all__ = [
    "AUTHORED_KINDS",
    "CSV_QUOTINGS",
    "DERIVED_KINDS",
    "HOUSE_TABLES",
    "HOUSE_TEXT_KINDS",
    "LIBRARY_KINDS",
    "POWER_SLOT",
    "SHEET_KINDS",
    "BoxKey",
    "ConnectorView",
    "ConnectorViewHint",
    "DesignationForm",
    "DrawingLibrary",
    "DrawingSet",
    "ExportForm",
    "FrameCell",
    "FrameForm",
    "GroupSheet",
    "HouseProfile",
    "ItemOrder",
    "LayoutSheet",
    "LinkMarker",
    "Lists",
    "MarkerPair",
    "MarkerSide",
    "Membership",
    "OrderHint",
    "Orientation",
    "OverviewMode",
    "OverviewRef",
    "OverviewRefKind",
    "Page",
    "PageGroup",
    "PageRole",
    "PaperChoice",
    "PlacementView",
    "PowerSymbol",
    "Profile",
    "ReferenceText",
    "RevisionForm",
    "RevisionTableForm",
    "SheetFormat",
    "SheetKind",
    "Shown",
    "Side",
    "StarKind",
    "StubText",
    "SymbolChoice",
    "TitleBlockForm",
    "WireLabelText",
    "WiringForm",
    "Words",
    "default_profile",
    "front_pages_records",
    "house_records",
    "layout_of",
    "page_slice",
    "paper_choice",
    "profile_of",
    "sheet_for",
    "sheet_format_of",
    "sheet_format_record",
    "tuning_of",
]
