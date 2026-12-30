"""Document drafts: name, subject, pages, cover and notes text."""

from typing import Any
from xml.etree import ElementTree as ET
lazy from pathlib import Path

from fransys_author.surface import Device, Location, Scope, added_unit, covered_id

from fransys_model.derive import PageForm, has_form, subject_kind
from fransys_model.kernel import Draft, Id, make_id
from fransys_model.vocab import Document as ModelDocument
from fransys_model.vocab import PageKind, SubjectKind

from ._origin import caller_origin
from ._out_dir import path
from ._subjects import unit_of
from .errors import FransysError


def engine_subject(subject: object) -> object:
    """A surface `Device` as its model item `Id`; else as is."""
    if isinstance(subject, Device):
        return subject.id
    return subject


def _id_subject_ids(subject: Id[Any]) -> tuple[Id[Any] | None, Id[Any] | None, str | None]:
    kind = subject_kind(subject)
    if kind is SubjectKind.ASPECT_NODE:
        return subject, None, None
    if kind is SubjectKind.UNIT:
        return None, subject, None
    msg = f"a document subject id must be an aspect_node or a unit id, not a {subject.kind!r} id"
    raise FransysError(msg)


def _subject_ids(subject: object) -> tuple[Id[Any] | None, Id[Any] | None, str | None]:
    """`(location, unit, unit_name)`, at most one set, from a subject value.

    `None` is the system's. A `str` stays authored text; `derive.document_unit` resolves it. Any other raises `FransysError`.
    """
    if subject is None:
        return None, None, None
    if isinstance(subject, str):
        return None, None, subject
    if isinstance(subject, Id):
        return _id_subject_ids(subject)
    if isinstance(subject, Location):
        return subject.id, None, None
    unit = added_unit(subject)
    if unit is None and isinstance(subject, Scope):
        unit = unit_of(subject, "a unit Scope document subject", "a Location or unit Id instead")
    if unit is not None:
        return None, unit, None
    msg = (
        "a document subject must be a Location, a unit Scope with a unit, what `d.add` returned, "
        "a model Id, a unit release's name (a str), "
        f"or None (the whole system), not {type(subject).__name__}"
    )
    raise FransysError(msg)


_NAMED_PAGES = (PageKind.COVER, PageKind.NOTES, PageKind.CONTENTS, PageKind.HARNESS_DRAWING, PageKind.CABLE_LIST, PageKind.CORE_LIST)


def _named_id(one: object) -> Id[Any]:
    """One entry of a `covers=` tuple as its item id: a cable or harness handle, or an item `Id`."""
    if isinstance(one, Id) and subject_kind(one) is SubjectKind.ITEM:
        return one
    if (found := covered_id(one)) is None:
        msg = f"a covers= tuple names cables and harnesses, not a {type(one).__name__}: give a location or unit alone, in its own document"
        raise FransysError(msg)
    return found


def _named(covers: tuple[object, ...], kinds: tuple[PageKind, ...]) -> tuple[Id[Any], ...]:
    """The items a `covers=` tuple names, each once, on the pages a cable document has."""
    if not covers:
        msg = "covers=() names nothing: give the cables and harnesses, or None for the whole system"
        raise FransysError(msg)
    found = tuple(_named_id(one) for one in covers)
    if len(set(found)) != len(found):
        msg = "covers= names a cable or harness twice: give each once"
        raise FransysError(msg)
    if refused := [kind.name for kind in kinds if kind not in _NAMED_PAGES]:
        msg = f"a document of named cables takes {', '.join(k.name for k in _NAMED_PAGES)}, not {', '.join(refused)}"
        raise FransysError(msg)
    return found


def _names_items(covers: tuple[object, ...]) -> bool:
    """Whether a tuple of `covers=` names cables, and is no `d.add` result or names alone."""
    return added_unit(covers) is None and (not covers or not all(isinstance(one, str) for one in covers))


def _page_kinds(pages: tuple[PageKind, ...]) -> tuple[PageKind, ...]:
    """`pages` in canonical order, each once."""
    if not isinstance(pages, tuple) or not all(isinstance(kind, PageKind) for kind in pages):
        msg = f"pages takes a tuple of PageKind, not {pages!r}"
        raise FransysError(msg)
    return tuple(kind for kind in PageKind if kind in pages)


def _texts(cover: Path | None, kinds: tuple[PageKind, ...]) -> tuple[str | None, str | None]:
    """The cover's text and the notes text beside it; a cover goes with a COVER page and only then."""
    if (cover is None) == has_form(kinds, PageForm.COVER):
        msg = "a document with a COVER page needs cover=" if cover is None else "cover= needs PageKind.COVER in pages"
        raise FransysError(msg)
    if cover is None:
        return None, None
    cover_text = path(cover, "cover").read_text(encoding="utf-8")
    notes_path = cover.with_name(f"{cover.stem}.notes.md")
    return cover_text, notes_path.read_text(encoding="utf-8") if notes_path.exists() else None


def _logo_text(logo: Path) -> str:
    """The logo file's text; its root element is `svg`."""
    text = path(logo, "logo").read_text(encoding="utf-8")
    try:
        root = ET.fromstring(text).tag  # noqa: S314 - the consumer's own logo file (R6703, spec 1.3)
    except ET.ParseError:
        root = ""
    if root.rpartition("}")[2] != "svg":
        msg = f"logo {logo} is not an SVG file: pass a file whose root element is svg"
        raise FransysError(msg)
    return text


def document(  # noqa: PLR0913 - R7054 ruling 1 fixes this signature
    name: str,
    covers: object,
    *,
    pages: tuple[PageKind, ...],
    cover: Path | None = None,
    logo: Path | None = None,
    notice: str = "",
) -> Draft:
    """Output: author a document record from a name, what it covers, its pages and a cover file.

    Returns a `Draft`. `name` is the file's name and the document's key: two documents with one name
    are refused. `covers` is what `d.location(...)` returns, a unit release name (`str`), a unit
    Scope or `d.add` result, a unit or location `Id`, a tuple of cables and harnesses, or `None` (the whole system).
    `cover` is required when `pages` holds `COVER` and refused when it does not; its optional
    `<stem>.notes.md` gives the NOTES page. Reads both (a missing cover raises `FileNotFoundError`)
    and the optional `logo` SVG for the title block; `notice` is the title block's IP notice.
    A `str` path, a `pages` that is no tuple of `PageKind` or a logo that is no SVG raises `FransysError`.

    Does not build, render or read files at render time; has no `notes` argument.
    """
    if not isinstance(name, str) or not name:
        msg = f"a document name is a non-empty str, not {name!r}"
        raise FransysError(msg)
    kinds = _page_kinds(pages)
    cover_text, notes_text = _texts(cover, kinds)
    logo_text = None if logo is None else _logo_text(logo)
    named = _named(covers, kinds) if isinstance(covers, tuple) and _names_items(covers) else ()
    location_id, unit_id, unit_name = _subject_ids(None if named else covers)
    key = ("document", name)
    record = ModelDocument(
        id=make_id(ModelDocument, key),
        key=key,
        name=name,
        pages=kinds,
        location=location_id,
        unit=unit_id,
        unit_name=unit_name,
        items=named,
        cover=cover_text,
        notes=notes_text,
        logo=logo_text,
        notice=notice,
    )
    draft = Draft()
    draft.add(record, origin=caller_origin())
    return draft
