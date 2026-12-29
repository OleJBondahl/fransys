"""Load a part library into a Draft.

`load_path` runs `lint` first and raises `PartLibraryError` if it finds an `ERROR`; from
then on every field lint checked is trusted, so the record-building code below is
straight-line: no second, weaker validation happens here.
"""

import sys
from contextlib import contextmanager
from decimal import Decimal
from importlib.resources import as_file, files
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Generator

from fransys_model.derive import refuses
from fransys_model.kernel import Draft, Id, Origin, make_id
from fransys_model.vocab import (
    CableProductFacet,
    CorePair,
    FootprintFacet,
    Part,
    PartCategory,
    PartLibrary,
    PcbFacet,
    SupplyFacet,
)

from . import _part_links, _ratings, _toml
from ._errors import PartLibraryError
from ._fields import OPERATED_BY_WORDS
from ._function_build import _build_function, _PartContext
from .lint import lint

__all__ = ["PartLibraryError", "library_root", "load", "load_path"]


def _loaded_libraries() -> list[str]:
    """The imported top-level packages that hold a `library.toml`, sorted."""
    found = []
    for name, module in sorted(sys.modules.items()):
        paths = getattr(module, "__path__", None)
        if "." not in name and paths and any((Path(p) / "library.toml").is_file() for p in paths):
            found.append(name)
    return found


@contextmanager
def library_root(package: str) -> Generator[Path]:
    """The folder of the part library in the installed data package `package`.

    Raises `ModuleNotFoundError` that names `package` and the part libraries already imported.
    """
    try:
        cm = as_file(files(package))
    except ModuleNotFoundError as error:
        loaded = ", ".join(_loaded_libraries()) or "none"
        msg = f"no part library {package!r} is installed (import name, as in fr.design({package!r})); part libraries loaded in this process: {loaded}"
        raise ModuleNotFoundError(msg, name=package) from error  # the importlib error of a missing library, kept on purpose (KI-058)
    with cm as root:
        yield root


def load(package: str) -> Draft:
    """Load the part library shipped by an installed data package.

    Args:
        package: Import name of the data package, for example ``"demo_parts"``.

    Returns:
        A Draft holding the library's part, template, link and facet records. Every record's
        origin names the part file and line it came from.
    """
    with library_root(package) as root:
        return load_path(root)


def load_path(root: Path) -> Draft:
    """Load the part library in the directory `root` (the directory holding ``library.toml``).

    Returns:
        The same Draft `load` gives for an installed package.

    Raises:
        PartLibraryError: `lint(root)` found an `ERROR`. Nothing is built.
    """
    root = Path(root)
    findings = lint(root)
    if refuses(findings):
        raise PartLibraryError(findings)

    draft = Draft()
    library_parsed = _toml.parse(root / "library.toml", relative_to=root)
    # `errors` is empty, so lint already ruled out TOML_INVALID: `.data` parsed clean.
    library_data = library_parsed.data
    if library_data is None:
        return draft
    library_key = ("part_library", library_data["name"])
    library_id = make_id(PartLibrary, library_key)
    draft.add(
        PartLibrary(
            id=library_id,
            key=library_key,
            name=library_data["name"],
            version=library_data["version"],
        ),
        origin=Origin(file=library_parsed.path, line=1, note=""),
    )

    parts_dir = root / "parts"
    part_files = sorted(parts_dir.glob("*.toml")) if parts_dir.is_dir() else ()
    for file_path in part_files:
        _build_part_file(draft, _toml.parse(file_path, relative_to=root), library_id, library_data["name"])
    return draft


def _origin(parsed: _toml.ParsedFile, key: _toml.TablePath) -> Origin:
    return Origin(file=parsed.path, line=parsed.origins.get(key, 1), note="")


def _build_part_file(draft: Draft, parsed: _toml.ParsedFile, library_id: Id[PartLibrary], library_name: str) -> None:
    # `load_path` only reaches here after `lint` found no ERROR, so `.data` parsed clean.
    data = parsed.data
    if data is None:
        return
    part_data = data["part"]
    # a part with no MPN is keyed by its library and file stem; `mpn` and `manufacturer` are both set or both omitted (lint)
    part_key = ("part", part_data["manufacturer"], part_data["mpn"]) if "mpn" in part_data else ("part", library_name, Path(parsed.path).stem)
    part = _PartContext(key=part_key, id=make_id(Part, part_key))
    draft.add(
        Part(
            id=part.id,
            key=part_key,
            mpn=part_data.get("mpn"),
            manufacturer=part_data.get("manufacturer"),
            description=part_data["description"],
            category=PartCategory(part_data["category"]),
            class_code=part_data["class_code"],
            library=library_id,
            operated_by=OPERATED_BY_WORDS[part_data["operated_by"]] if "operated_by" in part_data else None,
            catalogue_description=part_data.get("catalogue_description"),
            value=part_data.get("value", ""),
        ),
        origin=_origin(parsed, ("part",)),
    )
    for index, entry in enumerate(data.get("function", ())):
        _build_function(draft, entry, index, part, parsed)
    _part_links.build(draft, data, part_key, parsed)
    _build_supplies(draft, data, part, parsed)
    _build_facets(draft, data, part, parsed)
    if "rating" in data:
        _ratings.add_part_rating(draft, data["rating"], part.id, part_key, _origin(parsed, ("rating",)))
    _ratings.add_part_block(draft, data, part_key, parsed.path, parsed.origins)


def _build_supplies(draft: Draft, data: _toml.Table, part: _PartContext, parsed: _toml.ParsedFile) -> None:
    for index, supply in enumerate(data.get("supply", ())):
        key = (*part.key, "supply", supply["supplier"], supply["supplier_part_number"])
        draft.add(
            SupplyFacet(
                id=make_id(SupplyFacet, key),
                key=key,
                subject=part.id,
                supplier=supply["supplier"],
                supplier_part_number=supply["supplier_part_number"],
                note=supply.get("note", ""),
            ),
            origin=_origin(parsed, ("supply", index)),
        )


def _build_facets(draft: Draft, data: _toml.Table, part: _PartContext, parsed: _toml.ParsedFile) -> None:
    if "footprint" in data:
        footprint = data["footprint"]
        key = (*part.key, "footprint")
        draft.add(
            FootprintFacet(id=make_id(FootprintFacet, key), key=key, subject=part.id, library=footprint["library"], name=footprint["name"]),
            origin=_origin(parsed, ("footprint",)),
        )
    if "cable_product" in data:
        _build_cable_product(draft, data["cable_product"], part, _origin(parsed, ("cable_product",)))
    if "pcb" in data:
        key = (*part.key, "pcb")
        draft.add(
            PcbFacet(id=make_id(PcbFacet, key), key=key, subject=part.id, revision=data["pcb"]["revision"]),
            origin=_origin(parsed, ("pcb",)),
        )


def _build_cable_product(draft: Draft, cable_product: _toml.Table, part: _PartContext, origin: Origin) -> None:
    key = (*part.key, "cable_product")
    draft.add(
        CableProductFacet(
            id=make_id(CableProductFacet, key),
            key=key,
            subject=part.id,
            core_colours=tuple(cable_product["core_colours"]),
            cross_section_mm2=None if cable_product["cross_section_mm2"] == "unknown" else Decimal(cable_product["cross_section_mm2"]),
            shielded=cable_product["shielded"],
            pairs=tuple(CorePair(cores=tuple(pair["cores"]), screen=pair.get("screen")) for pair in cable_product.get("pairs", ())),
        ),
        origin=origin,
    )
