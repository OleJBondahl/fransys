"""The one home of the file name each export gets (decision 0033, root 0117, root 0185).

A function of the model alone, so `write` and the overview page name a file the same way.
"""

from fransys_model.vocab.tables import projects
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.layout import Page
lazy from fransys_model.vocab.core import Item, Unit
lazy from fransys_model.vocab.document import Document

from .designation import (
    is_own_unit_root,
    printed_designation,
    reference_designation,
)
from .facts.export_signs import fold_signs, name_key
from .facts.house_settings import export_form_of
from .release_identity import release_identity
from .revision_text import revision_text
lazy from .page_reference_text import pdf_page

__all__ = [
    "document_export_name",
    "export_fragment",
    "export_name",
    "export_prefix",
    "export_ref",
    "export_set_name",
    "name_key",
    "reference_fragment",
]


def export_fragment(model: Model, designation: str) -> str:
    """`designation` as an export-name fragment: leading sign dropped, each sign the `ref_sign`.

    With the default `-`, `=A1+C1-K1` gives `A1-C1-K1`.
    """
    return fold_signs(model, designation[1:])


def reference_fragment(model: Model, item: Id[Item]) -> str:
    """The `<ref>` export-name fragment of `item`: a strip `+C1-X1` gives `C1-X1`.

    Names a per-item export in `out/all/` (`unit=None`) and a netlist intermediate.
    """
    return export_fragment(model, reference_designation(model, item))


def export_ref(model: Model, item: Id[Item], unit: Id[Unit] | None) -> str:
    """The name fragment of `item`'s per-item export in the folder of `unit`.

    Unit-relative `printed_designation` through `export_fragment`; the sole root of a unit with no nested unit gives "".
    """
    if unit is None:
        return reference_fragment(model, item)
    if is_own_unit_root(model, item, unit):
        return ""
    return export_fragment(model, printed_designation(model, item, unit=unit))


def export_set_name(model: Model, unit: Id[Unit] | None) -> str:
    """The name of `unit`'s export set.

    A unit's set is its release's name, the same for every instance; a system write with no Project
    has no prefix, which keeps today's names.
    """
    if unit is None and not projects(model):
        return ""
    return release_identity(model, unit).name


def export_prefix(model: Model, unit: Id[Unit] | None) -> str:
    """`unit`'s export name prefix, `<set name><version sign><V>.<R>`.

    A unit's prefix never depends on the Project; its version and revision come from its release.
    The system's come from the Project; empty when `export_set_name` is.
    """
    set_name = export_set_name(model, unit)
    if not set_name:
        return ""
    identity = release_identity(model, unit)
    sign = export_form_of(model).version_sign
    return f"{set_name}{sign}{revision_text(identity.version, identity.revision)}"


def export_name(
    model: Model,
    unit: Id[Unit] | None,
    extension: str,
    *,
    kind: str | None = None,
    fragment: str | None = None,
) -> str:
    """`<prefix>[<join><kind>][<join><fragment>].<extension>`; an empty part is left out.

    The one place prefix, kind and fragment are joined; the prefix is `export_prefix`.
    """
    joined = export_form_of(model).name_join.join(part for part in (export_prefix(model, unit), kind, fragment) if part)
    return f"{joined}.{extension}"


def document_export_name(record: Document, extension: str = "pdf", *, page: tuple[Model, Page] | None = None) -> str:
    """One document's file name (`extension`, the PDF's by default): its declared name.

    A `page` adds `page_sign` and its printed PDF page number, after the `name_join`.
    """
    name = record.name
    if page is not None:
        model, drawn = page
        form = export_form_of(model)
        name = form.name_join.join((name, f"{form.page_sign}{pdf_page(model, record.id, drawn)}"))
    return f"{name}.{extension}"
