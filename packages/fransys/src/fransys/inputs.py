"""The canonical digest of what a build is given, for tools that pair two builds by input."""

import json
lazy from collections.abc import Mapping
lazy from pathlib import Path

from fransys_model.kernel import Draft, merge, model_digest, record_hashes, render_id

from . import _args
from ._release_reader import tree_hash
from .settings import Settings
from .settings import settings as default_settings

__all__ = ["input_digest"]

_OWN_TABLES = ("paper", "paper_by_kind", "font", "pdf", "look", "layout")


def input_digest(drafts: tuple[Draft | _args.Design, ...], settings: Settings | None = None, *, releases: Path | None = None) -> str:
    """One hash of a build's input: the merged drafts' records and aliases, the settings that differ from our defaults, `releases` content.

    No origin, source or tree enters it: one input has one digest anywhere. A `Design` stands for its library and its draft.
    `settings=None` means our defaults. `releases` is hashed by the content of its files, never by its path.
    """
    merged = merge(*_args.drafts_of(drafts))
    parts = {render_id(key): found for key, found in record_hashes(merged.records()).items()}
    parts |= {f"alias {render_id(old)}": render_id(new) for old, new in merged.alias_map().items()}
    if settings is not None:
        base = _tables(default_settings())
        for name, table in _tables(settings).items():
            if table != base.get(name):
                parts[f"settings {name}"] = json.dumps({str(k): v for k, v in table.items()}, sort_keys=True, default=str)
    if releases is not None:
        parts["releases"] = tree_hash(releases)
    return model_digest(parts)


def _tables(settings: Settings) -> dict[str, Mapping[str, object]]:
    """Every settings table by name: the six fields, then each other merged table."""
    fields: dict[str, Mapping[str, object]] = {name: getattr(settings, name) for name in _OWN_TABLES}
    return {**fields, **{n: settings.table(n) for n in settings.table_names if n not in fields}}
