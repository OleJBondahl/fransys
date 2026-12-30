"""Fransys facade: pipeline, findings policy, file writing.

Documentation: https://fransys.bondahl.no/ (the site is the official copy,
not the installed files). Look a name or a finding code up with `python -m fransys help KEY`.
"""

from typing import NoReturn

from fransys_author import AuthorError
from fransys_author.surface import (
    AC_CONTROL,
    AC_L1,
    AC_L2,
    AC_L3,
    AC_N,
    AI,
    AO,
    BUSBAR,
    CONTROL,
    DC_CONTROL,
    DC_GROUND,
    DC_SIGNAL,
    DC_SUPPLY,
    DI,
    DO,
    GENERIC,
    SIGNAL,
    AcSupply,
    Cable,
    DcSupply,
    Design,
    Device,
    Fn,
    Layout,
    Location,
    Run,
    SupplyRail,
    Terminal,
    TerminalBlock,
    TerminalStrip,
    Throw,
    TypedDevice,
    TypedFn,
    UnitDef,
    earth,
    interlock,
    layout,
    mate,
    pair,
    parallel,
    refuse,
    series,
    unit,
)
from fransys_parts import PartLibraryError

from fransys_model import elecdef
from fransys_model.derive.docs_site import version_url
from fransys_model.kernel import Draft, Finding, FreezeError, MergeConflictError, Model, Severity
from fransys_model.layout import ConnectorView
from fransys_model.vocab import PageKind

from . import colours as colours
from ._exports import export_names, write
from ._origin import origin, tag
from ._release_cmds import diff, rebaseline, release, verify
from ._release_reader import Release, releases
from ._report import report
from ._version import __version__
from .design import design
from .documents import document
from .errors import FransysError
from .parts_module import parts_module
from .pipeline import BuildFailedError, BuildResult, build, check, lint, parts
from .readability import readability
from .settings import Settings, SettingsError, settings

__doc__ += f"\nThis install, {__version__}: {version_url(__version__)} (agents: {version_url(__version__)}llms.txt)."


L1 = elecdef.ConductorMark.L1
L2 = elecdef.ConductorMark.L2
L3 = elecdef.ConductorMark.L3
N = elecdef.ConductorMark.N
L_PLUS = elecdef.ConductorMark.L_PLUS
L_MINUS = elecdef.ConductorMark.L_MINUS
M = elecdef.ConductorMark.M
PE = elecdef.ConductorMark.PE


def __getattr__(name: str) -> NoReturn:
    """Refuse a missing name of `fr`: a removed one names its new spelling (deleted at the 0.23 tag)."""
    refuse("fr", name)


__all__ = [
    "AC_CONTROL",
    "AC_L1",
    "AC_L2",
    "AC_L3",
    "AC_N",
    "AI",
    "AO",
    "BUSBAR",
    "CONTROL",
    "DC_CONTROL",
    "DC_GROUND",
    "DC_SIGNAL",
    "DC_SUPPLY",
    "DI",
    "DO",
    "GENERIC",
    "L1",
    "L2",
    "L3",
    "L_MINUS",
    "L_PLUS",
    "PE",
    "SIGNAL",
    "AcSupply",
    "AuthorError",
    "BuildFailedError",
    "BuildResult",
    "Cable",
    "ConnectorView",
    "DcSupply",
    "Design",
    "Device",
    "Draft",
    "Finding",
    "Fn",
    "FransysError",
    "FreezeError",
    "Layout",
    "Location",
    "M",
    "MergeConflictError",
    "Model",
    "N",
    "PageKind",
    "PartLibraryError",
    "Release",
    "Run",
    "Settings",
    "SettingsError",
    "Severity",
    "SupplyRail",
    "Terminal",
    "TerminalBlock",
    "TerminalStrip",
    "Throw",
    "TypedDevice",
    "TypedFn",
    "UnitDef",
    "build",
    "check",
    "design",
    "diff",
    "document",
    "earth",
    "elecdef",
    "export_names",
    "interlock",
    "layout",
    "lint",
    "mate",
    "origin",
    "pair",
    "parallel",
    "parts",
    "parts_module",
    "readability",
    "rebaseline",
    "release",
    "releases",
    "report",
    "series",
    "settings",
    "tag",
    "unit",
    "verify",
    "write",
]
