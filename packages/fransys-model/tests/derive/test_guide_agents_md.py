"""`AGENTS.md`'s paste-able block names the mechanism an agent uses to find the installed
guide, in its offline line. This proves that mechanism works: it extracts the expression
that line gives in backticks and executes it, rather than checking a hand-copied
duplicate string against it.
"""

import importlib.resources
import re
import subprocess
import sys

from fransys_model.derive.docs_site import SITE_URL

_FENCE = re.compile(r"```(\w*)[^\n]*\n(.*?)\n```", re.DOTALL)


def _agents_md_text() -> str:
    return importlib.resources.files("fransys").joinpath("guide", "AGENTS.md").read_text(encoding="utf-8")


def _mechanism_expression(text: str) -> str:
    """The folder-finding expression the paste-able block's offline line gives in backticks."""
    found = re.search(r"`(importlib\.resources\.files\([^`]*)`", _route_block(text))
    assert found is not None
    return str(found.group(1))


def test_agents_md_has_no_python_fence():
    assert "```python" not in _agents_md_text()


def test_agents_md_mechanism_actually_loads_the_guide():
    """Extract the folder-finding expression `AGENTS.md` names, then execute it (not a
    second, independently-written copy of it) to load `index.md` through it for real."""
    expression = _mechanism_expression(_agents_md_text())
    call = expression + '.joinpath("index.md").read_text(encoding="utf-8")'
    # Scoped to just `importlib` (so `importlib.resources...`, exactly as named, resolves);
    # no other builtins, since the extracted call needs none.
    result = eval(call, {"__builtins__": {}, "importlib": importlib}, {})  # noqa: S307 -- evals a guide snippet with only `importlib` in scope
    assert result.startswith("# Find the call for a task")


def test_agents_md_points_at_index_and_part_file_contract():
    text = _agents_md_text()
    assert "index.md" in text
    assert f"{SITE_URL}X.Y.Z/contracts/part-file/index.md" in text


def _route_block(text: str) -> str:
    blocks: list[str] = [str(body) for lang, body in _FENCE.findall(text) if lang == "markdown"]
    (block,) = blocks
    return block


def test_agents_md_is_at_most_250_words():
    assert len(_agents_md_text().split()) <= 250


def test_the_block_names_both_llms_files_the_markdown_twin_and_the_one_import():
    block = _route_block(_agents_md_text())
    assert f"{SITE_URL}latest/llms.txt" in block
    assert "`.md` URL, not its HTML" in block
    assert "`import fransys as fr`" in block


def test_agents_md_holds_a_paste_able_route_block():
    """H2: one `markdown` fence of at most 5 lines names the site for the installed version,
    `help KEY` and the installed guide as the offline fallback; the page links Type checking."""
    text = _agents_md_text()
    block = _route_block(text)
    assert len(block.splitlines()) <= 5
    assert f"{SITE_URL}X.Y.Z/llms.txt" in block
    assert 'importlib.metadata.version("fransys")' in block
    assert "python -m fransys help KEY" in block
    assert "Offline only" in block
    assert 'importlib.resources.files("fransys")' in block
    assert "](keywords.md#type-checking)" in text
    keywords = importlib.resources.files("fransys").joinpath("guide", "keywords.md")
    assert "\n## Type checking\n" in keywords.read_text(encoding="utf-8")


def test_the_block_help_command_runs():
    """H2: the `help KEY` line of the pasted block, with `write` for KEY, works as written."""
    (line,) = [ln for ln in _route_block(_agents_md_text()).splitlines() if "help KEY" in ln]
    command = re.search(r"`(python -m fransys help KEY)`", line)
    assert command is not None
    argv = command.group(1).replace("KEY", "write").split()
    argv[0] = sys.executable
    run = subprocess.run(argv, capture_output=True, text=True, check=False)  # noqa: S603 -- the block's own command
    assert run.returncode == 0
    assert run.stdout.startswith("fr.write(")


def test_the_index_tells_the_consumer_to_paste_the_block():
    index = importlib.resources.files("fransys").joinpath("guide", "index.md")
    text = index.read_text(encoding="utf-8")
    assert "[AGENTS.md](AGENTS.md)" in text
    assert "`CLAUDE.md`" in text


def test_the_block_points_at_the_engineer_method_and_the_selfcheck():
    block = _route_block(_agents_md_text())
    assert "`engineer`" in block
    assert "`selfcheck`" in block
