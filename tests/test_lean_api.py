"""`scripts/lean_api.py`: `api`, `_package_modules` (`just api <package>`).

Loaded like `test_lean_surface_types.py` loads `scripts/lean_surface_types.py`
(`importlib.util.spec_from_file_location`), since the script is not a package module. The
"""

from __future__ import annotations

import importlib
import re

import fransys
import pytest
from gate_scan import load_script

lean_api = load_script("fransys_lean_api_under_test", "lean_api.py")

_HEADER_RE = re.compile(r"^(fransys[\w.]*)\.(\w+)", re.MULTILINE)


def _headers(output: str) -> list[tuple[str, str]]:
    """Every `(module, name)` a printed block's own header line names, in order."""
    headers: list[tuple[str, str]] = [(str(a), str(b)) for a, b in _HEADER_RE.findall(output)]
    return headers


def test_fransys_pdf_gives_exactly_its_surface_names():
    """`fransys_pdf`'s `__all__` has 5 names; `api()` prints exactly those 5,
    including `FINDING_CODES`, a plain data value with no signature.
    """
    import fransys_pdf

    assert tuple(fransys_pdf.__all__) == (
        "FINDING_CODES",
        "PdfError",
        "body_size_mm",
        "check",
        "source",
    )
    output = lean_api.api("fransys_pdf")
    headers = _headers(output)
    assert [name for _module, name in headers] == list(fransys_pdf.__all__)
    assert all(module == "fransys_pdf" for module, _name in headers)


def test_fransys_pdf_output_is_byte_identical_across_two_calls():
    """Two calls on the same commit print the same bytes."""
    assert lean_api.api("fransys_pdf") == lean_api.api("fransys_pdf")


def test_model_package_maps_to_its_eighteen_surface_modules():
    """`_package_modules("fransys_model")` is exactly the eighteen public modules, sorted --
    the general prefix rule, not a special case for the model.
    """
    assert lean_api._package_modules("fransys_model") == (
        "fransys_model.derive",
        "fransys_model.derive.baseline",
        "fransys_model.derive.block_diagram",
        "fransys_model.derive.cable_drawing",
        "fransys_model.derive.docs_site",
        "fransys_model.derive.drawing_text",
        "fransys_model.derive.grid_mm",
        "fransys_model.derive.numbering_pins",
        "fransys_model.derive.order",
        "fransys_model.derive.page_nav",
        "fransys_model.derive.print_sizes",
        "fransys_model.elecdef",
        "fransys_model.kernel",
        "fransys_model.layout",
        "fransys_model.refdef",
        "fransys_model.vocab",
    )


def test_model_api_output_covers_all_eighteen_modules_own_names():
    """`api("fransys_model")` prints at least one header per one of the eighteen modules."""
    output = lean_api.api("fransys_model")
    modules_seen = {module for module, _name in _headers(output)}
    assert modules_seen == {
        "fransys_model.derive",
        "fransys_model.derive.baseline",
        "fransys_model.derive.block_diagram",
        "fransys_model.derive.cable_drawing",
        "fransys_model.derive.docs_site",
        "fransys_model.derive.drawing_text",
        "fransys_model.derive.grid_mm",
        "fransys_model.derive.numbering_pins",
        "fransys_model.derive.order",
        "fransys_model.derive.page_nav",
        "fransys_model.derive.print_sizes",
        "fransys_model.elecdef",
        "fransys_model.kernel",
        "fransys_model.layout",
        "fransys_model.refdef",
        "fransys_model.vocab",
    }


def test_fransys_maps_to_itself_and_its_surface_submodules():
    """`fransys`'s own surface also picks up `fransys.colours` and `fransys.inputs` (R4335),
    by the same prefix rule, with no special case.
    """
    assert lean_api._package_modules("fransys") == ("fransys", "fransys.colours", "fransys.inputs")


def test_unknown_package_fails_with_a_one_line_message():
    """A package name owning no surface module raises with exactly one line of message."""
    with pytest.raises(lean_api.UnknownPackageError) as excinfo:
        lean_api.api("not_a_real_package")
    message = str(excinfo.value)
    assert "\n" not in message
    assert "not_a_real_package" in message


def test_data_value_is_printed_with_no_signature_or_docstring():
    """`FINDING_CODES` (a tuple, not a def) prints as a bare header naming its type."""
    output = lean_api.api("fransys_pdf")
    codes_line = next(line for line in output.splitlines() if line.startswith("fransys_pdf.FINDING_CODES"))
    assert codes_line == "fransys_pdf.FINDING_CODES (tuple)"


def test_a_function_prints_a_real_signature():
    """`fransys_pdf.check`, a real function, prints a `(...)`-style call signature."""
    output = lean_api.api("fransys_pdf")
    check_line = next(line for line in output.splitlines() if line.startswith("fransys_pdf.check("))
    assert check_line == (
        "fransys_pdf.check(model: Model, svgs: Mapping[str, str], *, diagrams: tuple[DiagramSheet, ...], laid: CableSizes, "
        "pdf: Mapping[str, float]) -> tuple[Finding, ...]"
    )


def _one_page(module_path: str) -> str:
    """The whole surface of `module_path` as one markdown page."""
    names = importlib.import_module(module_path).__all__
    return str(lean_api.md_pages(module_path, names, f"`{module_path}`", "", 10**9)[0][2])


@pytest.mark.parametrize("module_path", ["fransys", "fransys_model.derive"])
def test_md_page_lists_every_name_of_all_exactly_once(module_path):
    """The markdown page has one `###` heading per `__all__` name, no more."""
    module = importlib.import_module(module_path)
    headings = re.findall(r"^### (\w+)$", _one_page(module_path), re.MULTILINE)
    assert sorted(headings) == sorted(module.__all__)
    assert len(headings) == len(set(headings))


@pytest.mark.parametrize("module_path", ["fransys", "fransys.derive"])
def test_the_owner_pages_hold_every_name_once(module_path):
    """DS10: the pages of one surface hold each `__all__` name exactly once."""
    held = [name for _, names in lean_api.owners(module_path) for name in names]
    assert sorted(held) == sorted(importlib.import_module(module_path).__all__)


def test_a_fransys_name_is_owned_by_the_page_help_names():
    """The owning page of a `fr` name is the one `python -m fransys help` prints."""
    from fransys import _help_names

    pages = [("a.md", ["the `mates` field"]), ("b.md", ["`fr.derive.mates` lists them"])]
    assert lean_api._owner("fransys.derive", "mates", pages) == "b.md"  # R5139: a bare word files nothing
    for page, names in lean_api.owners("fransys"):
        assert {getattr(_help_names.resolve(name), "page", None) for name in names} == {page}


def test_a_page_over_the_limit_splits_by_kind():
    """Under the limit one page; over it, one page per kind, named by the kind."""
    names = fransys.__all__
    whole = lean_api.md_pages("fransys", names, "T", "Lead.", 10**9)
    split = lean_api.md_pages("fransys", names, "T", "Lead.", len(whole[0][2]) // 4 - 1)
    assert [suffix for suffix, _, _ in whole] == [""]
    assert [suffix for suffix, _, _ in split] == ["-functions", "-classes", "-constants"]
    assert split[0][2].startswith("# T, functions\n\nLead.\n\n## Functions")


def test_a_group_over_the_limit_splits_into_titled_parts_in_name_order():
    """R5141: each part is under the limit and titled by its first and last name; names stay sorted."""
    pages = lean_api.md_pages("fransys", fransys.__all__, "T", "Lead.", 1000)
    functions = [(title, text) for suffix, title, text in pages if suffix.startswith("-functions-")]
    assert len(functions) > 1
    seen = []
    for title, text in functions:
        held = re.findall(r"^### (\w+)$", text, re.MULTILINE)
        assert title == f"T, functions: {held[0]} \u2013 {held[-1]}"
        assert len(text) // 4 <= 1000 or len(held) == 1
        seen += held
    assert seen == sorted(seen)
    assert len(seen) == len(set(seen))


def test_md_entry_has_signature_in_code_block():
    """A function's entry is its heading, then its `def` line in a python code block."""
    page = _one_page("fransys")
    assert re.search(r'### write\n\n```python title="Signature"\ndef write\(.*\)', page)


def test_md_page_groups_names_by_kind_each_group_sorted():
    """Three `## ` groups in order; every `__all__` name once; names sorted within a group."""
    page = _one_page("fransys")
    assert re.findall(r"^## (.+)$", page, re.MULTILINE) == ["Functions", "Classes", "Constants"]
    _, functions, classes, constants = re.split(r"^## .+$", page, flags=re.MULTILINE)
    seen = []
    for chunk in (functions, classes, constants):
        names = re.findall(r"^### (\w+)$", chunk, re.MULTILINE)
        assert names == sorted(names)
        seen += names
    assert sorted(seen) == sorted(fransys.__all__)
    assert "def write(" in functions
    assert "\nclass " in classes


@pytest.mark.parametrize("module_path", ["fransys", "fransys_model.derive"])
def test_no_signature_shows_a_private_module_path(module_path):
    """A surface signature prints `Design`, never `_args.Design`: both the md page and the text."""
    page = _one_page(module_path)
    signatures = re.findall(r"^def .*$", page, re.MULTILINE)
    assert signatures, "the page has function signatures to check"
    assert not [line for line in signatures if re.search(r"\b_\w+\.\w", line)]


def test_build_signature_prints_design_in_text_and_md():
    """`build`'s `_args.Design` annotation prints as the surface name `Design`."""
    assert "def build(*drafts: Draft | Design, " in _one_page("fransys")
    assert "(*drafts: Draft | Design, " in lean_api.api("fransys")
