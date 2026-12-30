"""The identity and the change words of one `Change` row (reports-0004, model-0279), one home."""

from itertools import zip_longest
lazy from collections.abc import Iterator

from fransys_model.kernel import JsonValue, SchemaError, read_json

from .baseline_facts import DIGESTED
lazy from .rows_baseline import Change


def change_identity(section: str, parts: tuple[str, ...]) -> str:
    """A `Change.parts` tuple as the bullet's identity text.

    One home for the shape so a report never rebuilds it; the parts are never parsed.
    """
    if section == "units":
        instance, name = parts
        return f"`{instance}` ({name})"
    if section in ("conductors", "mates"):
        a, b = parts
        return f"between `{a}` and `{b}`"
    (subject,) = parts
    return f"`{subject}`"


def change_clause(row: Change) -> str:
    """The words for what one `Change` row did: `added`, `removed`, `m A → B` or `m set to B`.

    One home for the wording so the change note and the stale-baseline cause never spell it twice.
    A digest says only that it changed, and a JSON value only the leaves that differ (R7514).
    """
    if row.change in ("added", "removed"):
        return row.change
    field = row.field.replace(".", " ") if row.section == "boundary" else row.field
    field, before, after = field.replace("_", " "), _plain(row.before), _plain(row.after)
    if row.section == "facts" and field.split()[-1] in DIGESTED:
        return f"{field} changed"
    old, new = _parsed(before), _parsed(after)
    if old is not None and new is not None:
        return "; ".join(_leaves(field, old, new)) or f"{field} changed"
    if old is not None or new is not None:
        return f"{field} {'added' if old is None else 'removed'}"
    return f"{field} {_before_after(before, after)}" if before else f"{field} set to {after}"


def _plain(text: str) -> str:
    """A value JSON wrote as one string, a number or a rating's text, without its quotes."""
    return text[1:-1] if text[:1] == text[-1:] == '"' and '"' not in text[1:-1] else text


def _parsed(text: str) -> tuple[JsonValue, ...] | None:
    """The objects and lists of a JSON value, `; `-joined ones as one; `None` for a plain text."""
    ones = text.split("; ")
    if not all(one.startswith(("{", "[")) for one in ones):
        return None
    try:
        values = [read_json(one) for one in ones]
    except SchemaError:  # an authored text that only starts like JSON
        return None
    return tuple(leaf for value in values for leaf in (value if isinstance(value, tuple) else (value,)))


def _leaves(path: str, before: JsonValue, after: JsonValue) -> Iterator[str]:
    """A clause for each leaf under `path` that differs, its path in words."""
    empty = (None, (), frozendict())
    before, after = _quantity(before), _quantity(after)
    if before == after or (before in empty and after in empty):
        return
    if before in empty or after in empty:
        yield f"{path} {'added' if before in empty else 'removed'}"
    elif isinstance(before, frozendict) and isinstance(after, frozendict):
        keys = [key for key in dict.fromkeys((*before, *after)) if key != "$class"]  # the slot's class, not authored
        for key in keys:
            step = path if len(keys) == 1 else f"{path} {key.replace('_', ' ')}"  # an object of one key is a wrapper
            yield from _leaves(step, before.get(key), after.get(key))
    elif isinstance(before, tuple) and isinstance(after, tuple):
        several = max(len(before), len(after)) > 1
        for at, (old, new) in enumerate(zip_longest(before, after), 1):
            yield from _leaves(f"{path} {at}" if several else path, old, new)
    else:
        yield f"{path} {_before_after(str(before), str(after))}"


def _quantity(data: JsonValue) -> JsonValue:
    """A `{unit, value}` object as the one leaf it is, `500 V`; anything else as it is."""
    if isinstance(data, frozendict) and data.keys() == {"unit", "value"}:
        return f"{data['value']} {data['unit']}"
    return data


def _before_after(before: str, after: str) -> str:
    """`before → after`: the one spelling of a change from one value to another."""
    return f"{before} → {after}"


def renamed_text(row: Change) -> str:
    """The note line of a `renamed` row: both designations from `parts`, never parsed."""
    old, new = row.parts
    return f"Renamed `{old}` → `{new}`."


def interface_text(before: str, after: str) -> str:
    """The note line of an interface change: `Interface 1 → 2.`."""
    return f"Interface {_before_after(before, after)}."
