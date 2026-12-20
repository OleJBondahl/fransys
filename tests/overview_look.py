"""The `[overview]` settings of our defaults and a text height of 8, as the facade passes them to `fransys_overview.html`."""

import tomllib
from pathlib import Path

LOOK = tomllib.loads((Path(__file__).parents[1] / "packages/fransys/src/fransys/settings.toml").read_text("utf-8"))["overview"] | {"text_height": 8}
