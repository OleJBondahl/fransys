"""Validator: one part library name carries one version (design/vocabulary.md 6, 7)."""

from collections import defaultdict
from typing import TYPE_CHECKING, Final

from fransys_model.kernel import natural_join
from fransys_model.vocab.codes import finding
from fransys_model.vocab.tables import part_libraries
lazy from fransys_model.kernel import Finding, findings_sorted

if TYPE_CHECKING:
    from fransys_model.kernel import Model
    from fransys_model.vocab.templates import PartLibrary

PART_LIBRARY_VERSION_CONFLICT: Final[str] = "PART_LIBRARY_VERSION_CONFLICT"


def check_part_library(model: Model) -> tuple[Finding, ...]:
    """Check no library name is recorded with two different versions.

    `PART_LIBRARY_VERSION_CONFLICT` (`ERROR`): two `PartLibrary` of one `name`, two `version`s.
    A hand-keyed pair gets here: `freeze()` re-derives no id. Sorted by `(code, subjects, message)`.
    """
    by_name: defaultdict[str, list[PartLibrary]] = defaultdict(list)
    for library in part_libraries(model).values():
        by_name[library.name].append(library)
    found = [
        finding(
            PART_LIBRARY_VERSION_CONFLICT,
            tuple(library.id for library in libraries),
            f"part library {name} is recorded with versions " + natural_join({library.version for library in libraries}),
        )
        for name, libraries in by_name.items()
        if len({library.version for library in libraries}) > 1
    ]
    return findings_sorted(found)
