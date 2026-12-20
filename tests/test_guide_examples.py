"""Every ```python``` block of the consumer guide's pages actually runs.

Deliberately not built once: each page gets its own fresh namespace so that a page's blocks
can build on each other (a later block reuses an earlier one's imports and variables) while
"""

import importlib
import importlib.util
import re
import sys
import tomllib
from importlib.resources import files
from pathlib import Path
from typing import Any

import first_party_imports
import pytest
from site_markdown import script_of

# The guide pages by filename stem, in nav order, from the nav's one home; `AGENTS.md` is not one
# of them. Parametrize id is the page name itself (e.g. `test_...[build]`): a listed page that does
# not exist surfaces as a normal, uncaught `FileNotFoundError` at its own test id.
# Found from the sibling helper, not `__file__`: the mutation sandbox runs a copy of this module
# alone and imports its helpers from the clone's `tests/`.
_ROOT = Path(first_party_imports.__file__).resolve().parents[1]
_NAV = tomllib.loads((_ROOT / "website" / "nav.toml").read_text(encoding="utf-8"))
GUIDE_PAGES = tuple(
    Path(path).stem
    for tab in _NAV["tab"]
    for item in tab["items"]
    for path in (item["pages"] if isinstance(item, dict) else [item])
    if path.startswith("guide/") and path != "guide/AGENTS.md"
)

_FENCE = re.compile(r"```python[^\n]*\n(.*?)```", re.DOTALL)


def _python_blocks(markdown: str) -> list[str]:
    """Every ```python fenced code block of `markdown`, its own text, in document order."""
    blocks: list[str] = [str(block) for block in _FENCE.findall(markdown)]
    return blocks


def _page_blocks(page: str) -> list[str]:
    """`page`'s python blocks, read through the installed package (a `FileNotFoundError`
    propagates uncaught for a page that does not exist yet)."""
    text = files("fransys").joinpath("guide", f"{page}.md").read_text(encoding="utf-8")
    return _python_blocks(text)


def run_blocks(page: str, blocks: list[str]) -> None:
    """Run `blocks` in one namespace; leave `sys.path`, `sys.modules` and the finder cache as found.

    The import caches are invalidated before each block: a block that creates a package in the
    working directory within the finder's cached directory mtime tick would not find it.
    """
    path, modules, finders = list(sys.path), set(sys.modules), set(sys.path_importer_cache)
    namespace: dict[Any, Any] = {}
    try:
        for block in blocks:
            importlib.invalidate_caches()
            exec(compile(block, f"<{page}.md>", "exec"), namespace, namespace)  # noqa: S102 (the page's own runnable block)
    finally:
        sys.path[:] = path
        for name in set(sys.modules) - modules:
            del sys.modules[name]
        for entry in set(sys.path_importer_cache) - finders:
            del sys.path_importer_cache[entry]


def test_guide_page_blocks_run(page, tmp_path, monkeypatch):
    blocks = _page_blocks(page)
    if page == "get-started":  # its script is run by test_website_example.py (docs-site design DS5)
        blocks.remove(script_of(files("fransys").joinpath("guide", f"{page}.md").read_text(encoding="utf-8")))
    page_dir = tmp_path / page
    page_dir.mkdir()
    monkeypatch.chdir(page_dir)
    run_blocks(page, blocks)


def test_a_block_creating_a_package_in_the_cached_tick_still_imports_it(tmp_path, monkeypatch):
    """UNDO: drop `importlib.invalidate_caches()` from `run_blocks`; block 2 cannot import."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)  # a __pycache__ would move the mtime
    first = "import sys\nsys.path.insert(0, '.')\nopen('one_mod.py', 'w').write('X = 1')\nimport one_mod\n"
    # Block 2 sets the directory's mtime back to what block 1's import cached: the same tick.
    second = (
        "import os\nstamp = os.stat('.').st_mtime_ns\n"
        "os.mkdir('two_pkg')\nopen('two_pkg/__init__.py', 'w').write('Y = 2')\n"
        "os.utime('.', ns=(stamp, stamp))\nimport two_pkg\nopen('imported', 'w').write(str(two_pkg.Y))\n"
    )
    run_blocks("tick", [first, second])
    assert (tmp_path / "imported").read_text(encoding="utf-8") == "2"


def test_run_blocks_restores_sys_path_and_modules(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    importlib.invalidate_caches()  # run_blocks drops stale finder entries; compare like with like
    before = list(sys.path), set(sys.modules), set(sys.path_importer_cache)
    block = "import sys\nsys.path.insert(0, '.')\nopen('gone_mod.py', 'w').write('')\nimport gone_mod\n"
    run_blocks("restore", [block])
    assert (list(sys.path), set(sys.modules), set(sys.path_importer_cache)) == before


def test_guide_page_imports_only_fransys(page):
    blocks = _page_blocks(page)
    violations: dict[int, set[str]] = {}
    for index, block in enumerate(blocks):
        found = first_party_imports.first_party_violations(block)
        if found:
            violations[index] = found
    assert violations == {}


def _load_lean_markdown() -> Any:
    spec = importlib.util.spec_from_file_location("guide_lean_markdown", _ROOT / "scripts" / "lean_markdown.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_LEAN = _load_lean_markdown()
_MD_TOKENS = tomllib.loads((_ROOT / "ceilings.toml").read_text(encoding="utf-8"))["limits"]["md_tokens"]
# A page's type is its tab (docs-site design DS4): Guides are how-to pages.
_TAB = {
    Path(path).stem: tab["title"]
    for tab in _NAV["tab"]
    for item in tab["items"]
    for path in (item["pages"] if isinstance(item, dict) else [item])
    if path.startswith("guide/")
}
# The task map and the worked examples are rebuilt with the Get started page (DS5).
_NO_ANATOMY = frozenset({"index", "examples"})
_RELEASE_TITLE = re.compile(r"# (Upgrade to|What is new in) \d+\.\d+")
_ADMONITION = re.compile(r"(?:!!!|\?\?\?\+?) (\w+)")


def _split_fences(lines: list[str]) -> tuple[list[str], list[str]]:
    """The lines outside code fences, and each fence's opening line."""
    outside: list[str] = []
    openings: list[str] = []
    inside = False
    for line in lines:
        if line.lstrip().startswith("```"):
            if not inside:
                openings.append(line.strip())
            inside = not inside
        elif not inside:
            outside.append(line)
    return outside, openings


def _heading_problems(outside: list[str]) -> list[str]:
    levels = [len(line) - len(line.lstrip("#")) for line in outside if re.match(r"#+ ", line)]
    problems = [f"heading level {level}" for level in levels[1:] if level not in {2, 3}]
    if levels[1:2] == [3]:
        problems.append("heading level skipped: H3 before the first H2")
    return problems


def _admonition_problems(outside: list[str]) -> list[str]:
    """Only note, tip and warning, and at most one to an H2 section (one to a screen)."""
    problems: list[str] = []
    held = 0
    for line in outside:
        held = 0 if line.startswith("## ") else held
        found = _ADMONITION.match(line)
        if found:
            held += 1
            if found[1] not in {"note", "tip", "warning"}:
                problems.append(f"admonition type {found[1]}")
            if held > 1:
                problems.append("a second admonition in one section")
    return problems


def _breaking_problems(outside: list[str]) -> list[str]:
    """In each release-note section the BREAKING bullets come first."""
    problems: list[str] = []
    other = False
    for line in outside:
        other = False if line.startswith("## ") else other
        if line.startswith("- BREAKING") and other:
            problems.append(f"BREAKING line after another: {line[:60]}")
        other = other or (line.startswith("- ") and not line.startswith("- BREAKING"))
    return problems


def label_problems(text: str) -> list[str]:
    """DS7 on any page: every code fence has a label line, and at most one admonition to a section."""
    outside, openings = _split_fences(text.splitlines())
    problems = _admonition_problems(outside)
    return problems + [f"code fence with no label line: {fence}" for fence in openings if 'title="' not in fence]


def anatomy_problems(tab: str, text: str, tmp_path: Path) -> list[str]:
    """Where a guide page's text breaks the page anatomy of its tab (DS4, DS7); empty when it holds."""
    lines = [line for line in text.splitlines() if not line.startswith("> Offline copy.")]
    outside, _ = _split_fences(lines)
    page = tmp_path / "page.md"
    page.write_text("\n".join(lines), encoding="utf-8")
    problems: list[str] = [str(v.reason) for v in _LEAN.opening_paragraph_violations([page], tmp_path)]
    problems += _heading_problems(outside) + label_problems(text)
    tokens = _LEAN.measure_md_tokens([page], tmp_path)["page.md"]
    if tokens > _MD_TOKENS:
        problems.append(f"{tokens} tokens, over {_MD_TOKENS}")
    if tab == "Guides":
        if not any(line.startswith("Needs: ") for line in outside):
            problems.append("how-to page with no Needs line")
        if [line for line in outside if line.startswith("## ")][-1:] != ["## Related"]:
            problems.append("how-to page that does not end in Related")
    if tab == "Releases":
        if not _RELEASE_TITLE.match(outside[0]):
            problems.append(f"release note title: {outside[0]}")
        problems += _breaking_problems(outside)
    return problems


def test_guide_page_anatomy(page, tmp_path):
    text = files("fransys").joinpath("guide", f"{page}.md").read_text(encoding="utf-8")
    if page in _NO_ANATOMY or page == "AGENTS":
        assert label_problems(text) == []
        return
    assert anatomy_problems(_TAB[page], text, tmp_path) == []


_BROKEN_PAGE = """# Title

one
two
three
four

#### Too deep

!!! danger
!!! note

```python
```
"""


def test_a_broken_page_fails_the_anatomy(tmp_path):
    """Can-fail: each rule names its breach."""
    found = anatomy_problems("Guides", _BROKEN_PAGE, tmp_path)
    for part in ("4 lines", "heading level 4", "type danger", "second admonition", "no label line", "no Needs line", "end in Related"):
        assert any(part in problem for problem in found), part
    assert [p.split(":")[0] for p in label_problems(_BROKEN_PAGE)] == [
        "admonition type danger",
        "a second admonition in one section",
        "code fence with no label line",
    ]
    release = anatomy_problems("Releases", "# Notes\n\nLead.\n\n- a\n- BREAKING: b\n", tmp_path)
    assert any("release note title" in problem for problem in release)
    assert any("BREAKING line after" in problem for problem in release)


def pytest_generate_tests(metafunc):
    if "page" in metafunc.fixturenames:
        metafunc.parametrize("page", [*GUIDE_PAGES, "AGENTS"], ids=[*GUIDE_PAGES, "AGENTS"])


# The pages plus AGENTS.md: the guide folder's whole file list, so every guide file is in the nav.
# Only meaningful once every guide file exists, which is why this
# assertion is not staged disabled inside an earlier commit: written here, at the point
# in this order's own sequence where all twelve are first committed together.
_EXPECTED_GUIDE_FILES = frozenset({f"{page}.md" for page in GUIDE_PAGES} | {"AGENTS.md"})


def test_all_guide_pages_and_agents_exist():
    """The installed package's `guide/` folder holds exactly the nav's guide pages and `AGENTS.md`,
    no more and no fewer -- a page renamed, dropped or left over from a probe is caught here.
    """
    guide_dir = files("fransys").joinpath("guide")
    found = {entry.name for entry in guide_dir.iterdir() if entry.name.endswith(".md")}
    missing = _EXPECTED_GUIDE_FILES - found
    extra = found - _EXPECTED_GUIDE_FILES
    assert not missing, f"guide/ is missing: {sorted(missing)}"
    assert not extra, f"guide/ has unexpected files: {sorted(extra)}"


@pytest.mark.private_input  # reads docs/FUTURE.md, which the export leaves out (R462)
def test_not_expressible_list_and_fieldbus_row():
    """part-file-fields.md lists what a part file cannot state; FUTURE.md keeps FIELDBUS-KIND, which no guide page names."""
    parts = files("fransys").joinpath("guide", "part-file-fields.md").read_text(encoding="utf-8")
    assert "## Not expressible in a part file" in parts
    for phrase in ("Cross-function pass-through", "Standby current", "Heat capacity"):
        assert phrase in parts, phrase
    future = (Path(__file__).resolve().parent.parent / "docs" / "FUTURE.md").read_text(encoding="utf-8")
    assert "`FIELDBUS-KIND`" in future
    assert not any("FIELDBUS" in files("fransys").joinpath("guide", f"{p}.md").read_text(encoding="utf-8") for p in GUIDE_PAGES)


def test_the_index_names_every_other_guide_page():
    """The guide index links each page by its file name, so a consumer can find it."""
    index = files("fransys").joinpath("guide", "index.md").read_text(encoding="utf-8")
    assert [page for page in GUIDE_PAGES if page != "index" and f"{page}.md" not in index] == []
