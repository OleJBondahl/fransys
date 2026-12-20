"""Domain facets: typed, per-subject facts layered onto a `Part`/`Item`/`Function`/etc.

design/facets.md. Adding a domain means adding a module here, never touching `core.py` or
`derive.closure`.
"""

from .assigned_designation import AssignedDesignationFacet
from .assigned_unit_tag import AssignedUnitTagFacet
from .cable import CableFacet, CableProductFacet, CoreFacet, CorePair, OpenCoreFacet
from .connector import ConnectorFacet
from .crimp import ContactFit, ContactsFacet
from .harness import HarnessFacet
from .pcb import FootprintFacet, PcbFacet
from .plc import PlcBindingFacet, PlcChannelFacet, PlcRequestFacet
from .rating import BlockFacet, OperatingFacet, PartRatingFacet, RatingFacet
from .reserved_designation import ReservedDesignationFacet
from .scaling import ScalingFacet
from .signal import SignalFacet
from .supply import SupplyFacet
from .terminal import TerminalFacet
from .wire import WireFacet
from .wire_row_hint import RowSpec, WireRowHint, WiringTable

__all__ = [
    "AssignedDesignationFacet",
    "AssignedUnitTagFacet",
    "BlockFacet",
    "CableFacet",
    "CableProductFacet",
    "ConnectorFacet",
    "ContactFit",
    "ContactsFacet",
    "CoreFacet",
    "CorePair",
    "FootprintFacet",
    "HarnessFacet",
    "OpenCoreFacet",
    "OperatingFacet",
    "PartRatingFacet",
    "PcbFacet",
    "PlcBindingFacet",
    "PlcChannelFacet",
    "PlcRequestFacet",
    "RatingFacet",
    "ReservedDesignationFacet",
    "RowSpec",
    "ScalingFacet",
    "SignalFacet",
    "SupplyFacet",
    "TerminalFacet",
    "WireFacet",
    "WireRowHint",
    "WiringTable",
]
