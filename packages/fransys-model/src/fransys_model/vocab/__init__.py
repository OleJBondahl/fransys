"""Domain layer: record kinds, facets, built on kernel."""

from fransys_model.kernel import register_namespaces, register_schema_version
from fransys_model.refdef import Aspect

from .aspects import AspectNode, Placement
from .codes import FINDING_CODES
from .colours import COLOUR_GRAMMAR, RESERVED_CODES
from .connectivity import Conductor, Mate, Node, RailGroup
from .core import Function, Item, Terminal, Unit, UnitRelease
from .designation_scheme import DESIGNATION_SCHEME, SCHEME
from .document import Document
from .enums import (
    ConductorKind,
    Energy,
    FunctionKind,
    NetClass,
    PageKind,
    PartCategory,
    PowerKind,
    ProtectionType,
    SubjectKind,
    TerminalBoundary,
)
from .facets import (
    AssignedDesignationFacet,
    AssignedUnitTagFacet,
    BlockFacet,
    CableFacet,
    CableProductFacet,
    ConnectorFacet,
    ContactFit,
    ContactsFacet,
    CoreFacet,
    CorePair,
    FootprintFacet,
    HarnessFacet,
    OpenCoreFacet,
    OperatingFacet,
    PartRatingFacet,
    PcbFacet,
    PlcBindingFacet,
    PlcChannelFacet,
    PlcRequestFacet,
    RatingFacet,
    ReservedDesignationFacet,
    RowSpec,
    ScalingFacet,
    SignalFacet,
    SupplyFacet,
    TerminalFacet,
    WireFacet,
    WireRowHint,
    WiringTable,
)
from .finding_ref import ref
from .instantiate import PartBundle
from .markings import identifier
from .operating import Operating
from .parallel_loop import LINK_KINDS, ParallelLoop
from .project import Project
from .rail_defaults import RAIL_DEFAULTS
from .revision import Revision
from .roles import LINK_STATES, THROW_ROLES
from .schema_version import SCHEMA_VERSION
from .supply_system import Rail, SupplySystem, supply_rail_row
from .tables import (
    Boundary,
    UnusedBoundary,
    UnusedTerminal,
    aspect_nodes,
    boundaries,
    conductors,
    facet_subject,
    facets_of,
    functions,
    items,
    nodes,
    part_libraries,
    parts,
    placements,
    projects,
    revisions,
    supply_systems,
    terminals,
    unit_releases,
    units,
)
from .templates import FunctionTemplate, InternalLink, Part, PartLibrary, TerminalTemplate
from .wiring_rows import WiringRow

# The kernel knows only `core`; the layers above name the rest, once, in this order. A
# reference may point at the same namespace or an earlier one (decision 0009).
register_namespaces("facet", "layout")
# The schema version is the electrical schema's: it moves with a vocab or layout kind, and the
# kernel stamps and checks the number registered here (model-0251).
register_schema_version(SCHEMA_VERSION)

__all__ = [
    "COLOUR_GRAMMAR",
    "DESIGNATION_SCHEME",
    "FINDING_CODES",
    "LINK_KINDS",
    "LINK_STATES",
    "RAIL_DEFAULTS",
    "RESERVED_CODES",
    "SCHEMA_VERSION",
    "SCHEME",
    "THROW_ROLES",
    "Aspect",
    "AspectNode",
    "AssignedDesignationFacet",
    "AssignedUnitTagFacet",
    "BlockFacet",
    "Boundary",
    "CableFacet",
    "CableProductFacet",
    "Conductor",
    "ConductorKind",
    "ConnectorFacet",
    "ContactFit",
    "ContactsFacet",
    "CoreFacet",
    "CorePair",
    "Document",
    "Energy",
    "FootprintFacet",
    "Function",
    "FunctionKind",
    "FunctionTemplate",
    "HarnessFacet",
    "InternalLink",
    "Item",
    "Mate",
    "NetClass",
    "Node",
    "OpenCoreFacet",
    "Operating",
    "OperatingFacet",
    "PageKind",
    "ParallelLoop",
    "Part",
    "PartBundle",
    "PartCategory",
    "PartLibrary",
    "PartRatingFacet",
    "PcbFacet",
    "Placement",
    "PlcBindingFacet",
    "PlcChannelFacet",
    "PlcRequestFacet",
    "PowerKind",
    "Project",
    "ProtectionType",
    "Rail",
    "RailGroup",
    "RatingFacet",
    "ReservedDesignationFacet",
    "Revision",
    "RowSpec",
    "ScalingFacet",
    "SignalFacet",
    "SubjectKind",
    "SupplyFacet",
    "SupplySystem",
    "Terminal",
    "TerminalBoundary",
    "TerminalFacet",
    "TerminalTemplate",
    "Unit",
    "UnitRelease",
    "UnusedBoundary",
    "UnusedTerminal",
    "WireFacet",
    "WireRowHint",
    "WiringRow",
    "WiringTable",
    "aspect_nodes",
    "boundaries",
    "conductors",
    "facet_subject",
    "facets_of",
    "functions",
    "identifier",
    "items",
    "nodes",
    "part_libraries",
    "parts",
    "placements",
    "projects",
    "ref",
    "revisions",
    "supply_rail_row",
    "supply_systems",
    "terminals",
    "unit_releases",
    "units",
]
