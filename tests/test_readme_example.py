"""The first python block of README.md is the script of the Get started page, byte for byte.

The README shows the one script the site and the tests run; a copy that drifts misleads.
"""

from importlib.resources import files
from pathlib import Path

from site_markdown import script_of

ROOT = Path(__file__).resolve().parent.parent


def test_readme_example_is_the_get_started_script() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    block = readme.split("```python\n", 1)[1].split("\n```", 1)[0]
    page = files("fransys").joinpath("guide", "get-started.md").read_text(encoding="utf-8")
    assert block + "\n" == script_of(page)
