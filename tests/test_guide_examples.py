"""Every ```python``` block of the consumer guide's pages actually runs.

Deliberately not built once: each page gets its own fresh namespace so that a page's blocks
can build on each other (a later block reuses an earlier one's imports and variables) while
"""

import importlib
import importlib.util
import re
import sys
import textwrap
import tomllib
from importlib.resources import files
from pathlib import Path
from typing import Any

import first_party_imports
import fransys as fr
import pytest
from _expected_codes import expect_codes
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


def run_blocks(page: str, blocks: list[str]) -> dict[int, fr.Design]:
    """Run `blocks` in one namespace and return the designs they bind; leave `sys.path`, `sys.modules` and the finder cache as found.

    The import caches are invalidated before each block: a block that creates a package in the
    working directory within the finder's cached directory mtime tick would not find it.
    """
    path, modules, finders = list(sys.path), set(sys.modules), set(sys.path_importer_cache)
    namespace: dict[Any, Any] = {}
    designs: dict[int, fr.Design] = {}
    try:
        for block in blocks:
            importlib.invalidate_caches()
            exec(compile(block, f"<{page}.md>", "exec"), namespace, namespace)  # noqa: S102 (the page's own runnable block)
            # after each block: a later block may rebind the name
            designs.update({id(value): value for value in namespace.values() if isinstance(value, fr.Design)})
    finally:
        sys.path[:] = path
        for name in set(sys.modules) - modules:
            del sys.modules[name]
        for entry in set(sys.path_importer_cache) - finders:
            del sys.path_importer_cache[entry]
    return designs


def test_guide_page_blocks_run(page, tmp_path, monkeypatch):
    blocks = _page_blocks(page)
    if page == "get-started":  # its script is run by test_website_example.py (docs-site design DS5)
        blocks.remove(script_of(files("fransys").joinpath("guide", f"{page}.md").read_text(encoding="utf-8")))
    page_dir = tmp_path / page
    page_dir.mkdir()
    monkeypatch.chdir(page_dir)
    built: list[Any] = []
    build = fr.build
    monkeypatch.setattr(fr, "build", lambda *a, **k: built.append(build(*a, **k)) or built[-1])
    run_blocks(page, blocks)
    if page == "drawing":  # a refusal example
        expect_codes(next(r for r in built if "ORDER_HINT_CYCLE" in [f.code for f in r.findings]), "ORDER_HINT_CYCLE")


def _is_correctness(finding: fr.Finding, classes: dict[str, list[str]]) -> bool:
    return finding.code in classes["correctness"] or (finding.severity is fr.Severity.ERROR and finding.code not in classes["looks"])


@pytest.mark.private_input  # reads internal/finding_classes.toml, which the export leaves out (R462)
@pytest.mark.internal_source
@pytest.mark.parametrize("worked", ["supplies", "strips", "series", "poles", "earth", "cables", "plc-channels", "units", "board-units"])
def test_a_worked_design_builds_with_no_correctness_finding(worked, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    classes = tomllib.loads((_ROOT / "internal" / "finding_classes.toml").read_text(encoding="utf-8"))
    designs = run_blocks(worked, _page_blocks(worked))
    assert designs
    assert [f.code for design in designs.values() for f in fr.build(design).findings if _is_correctness(f, classes)] == []


def _wrong_fences(page: str, text: str) -> dict[tuple[str, str], str]:
    return {(page, title): body for title, body in re.findall(r"""```text title="wrong: ([^"]*)"\n(.*?)```""", text, re.DOTALL)}


_FENCES = {k: v for p in GUIDE_PAGES for k, v in _wrong_fences(p, files("fransys").joinpath("guide", f"{p}.md").read_text(encoding="utf-8")).items()}
_LAMP = 'h1 = d.device("H2", "DEMO-LAMP-24")\n{}'
_UNIT = 'from fransys.colours import BU\n@fr.unit("demo-wrong", revision=1, interface_version=1, date="2026-01-01", text="t", by="AB")\n'
# (page, fence title) -> (AuthorError words, ERROR code, or "" where Fransys does not refuse (R6766); the code around the fence)
_WRONG = {
    ("strips", "one pin takes every load"): ("", "{}"),
    ("series", "a whole device in a series"): ("say which: K1.<function> in the series", "{}"),
    ("series", "a chain that starts and ends on loads"): ("", "{}"),
    ("poles", "three poles into a one-pole lamp"): ("leaves with 3 poles", _LAMP),
    ("earth", "fr.earth after the build"): ("fr.earth came after the draft was read", "{}"),
    ("cables", "a cable at the end of a series"): ("a cable sits between two elements", _LAMP),
    ("plc-channels", "an output request with no output module"): (
        "PLC_REQUEST_UNSERVABLE",
        'd = fr.design("demo_parts")\nk1 = d.device("K1", "DEMO-RLY-2CO-24")\n{}',
    ),
    ("units", "a place by its name"): ("location= takes a Location from d.location", "{}"),
    ("units", "a lowercase instance tag"): ("is not an IEC 81346 label: write U3", "{}"),
    ("board-units", "a board beside a relay in one unit"): ("BOARD_SHARES_UNIT", _UNIT + 'def w(d):\n{}d = fr.design("demo_parts")\nd.add(w, "U1")'),
}


def _outcome(page: str, body: str, template: str) -> str | fr.BuildResult:
    """The AuthorError of the fence on its page, else the build of the last design it binds."""
    code = template.format(textwrap.indent(body, "    " if "def " in template else ""))
    try:
        designs = run_blocks(page, [*_page_blocks(page), code])
    except fr.AuthorError as error:
        return str(error)
    return fr.build([*designs.values()][-1])


@pytest.mark.parametrize("key", [key for key, (expected, _) in _WRONG.items() if expected])
def test_a_wrong_way_is_refused(key, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    expected, template = _WRONG[key]
    got = _outcome(key[0], _FENCES[key], template)
    if isinstance(got, str):
        assert expected in got
    else:
        expect_codes(got, expected)


def test_every_wrong_fence_is_listed_and_a_new_fence_or_a_right_call_fails(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    new = _wrong_fences("cables", '```text title="wrong: new"\nx\n```')
    assert (set(_FENCES) ^ set(_WRONG), set(_FENCES | new) ^ set(_WRONG)) == (set(), set(new))
    assert not isinstance(_outcome("supplies", "x = 1\n", "{}"), str)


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
