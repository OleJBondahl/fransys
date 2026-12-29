"""Spied lists keep the last pass of the measure loop only: an earlier solve or write of a set is not what is drawn (R6614)."""

from contextlib import contextmanager
from dataclasses import replace
from typing import Any
lazy from collections.abc import Callable, Generator, Sequence

import pytest
from fransys_el import lay_out_core


def _drop(spans: list[tuple[list[Any], Any, int, int]]) -> None:
    """Delete each span a later span of the same list and key replaces, from the end of its list back."""
    last = {(id(seen), key): start for seen, key, start, _ in spans}
    for seen, key, start, end in sorted(spans, key=lambda s: -s[2]):
        if last[id(seen), key] != start:
            del seen[start:end]


def _restood(item: Any, moved: dict[Any, Any]) -> Any:
    """A caught write `item` with each (page, TAG text, annex) it holds standing where `moved` now has its annex."""
    if isinstance(item, list):
        return [_restood(x, moved) for x in item]
    if len(item) != 3 or (to := moved.get(item[2])) is None:  # a (page, text, annex) triple
        return item
    return item[0], replace(item[1], box=replace(item[1].box, x=to.box.x, y=to.box.y)), to


def _set_key(problem: Any) -> tuple[Any, frozenset[str]]:
    """The set a solve is of: its unit and symbols; a test's stand-in problem is its own key."""
    return getattr(problem, "unit", problem), frozenset(s.id for s in getattr(problem, "symbols", ()))


@contextmanager
def last_pass(solve_lists: Sequence[list[Any]] = (), write_lists: Sequence[list[Any]] = ()) -> Generator[None]:
    """While open, after each layout: `solve_lists` hold each set's last solve, `write_lists` the last pass's writes.

    A tag stood again alone after its write (R6802) is moved in the caught writes too.
    Enter it after the spies that fill the lists are patched in, so it stands around them.
    """
    spans: list[tuple[list[Any], Any, int, int]] = []

    def around(real: Callable[..., Any], lists: Sequence[list[Any]], key_of: Callable[[Any], Any]) -> Callable[..., Any]:
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            marks = [len(seen) for seen in lists]
            try:
                return real(*args, **kwargs)
            finally:
                key = key_of(args[0])
                spans.extend((seen, key, mark, len(seen)) for seen, mark in zip(lists, marks, strict=True) if len(seen) > mark)

        return wrapped

    lay, move = lay_out_core._lay_out, lay_out_core.moved_tags

    def moving(drawn: Any, was: Any, now: Any) -> Any:
        pairs = zip(was.annotations.annexes, now.annotations.annexes, strict=True)
        shifted = {a: b for a, b in pairs if a != b}
        for seen in write_lists:
            seen[:] = [_restood(x, shifted) for x in seen]
        return move(drawn, was, now)

    def laying(run: Any) -> Any:
        spans.clear()
        out = lay(run)
        _drop(spans)
        return out

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(lay_out_core, "solve", around(lay_out_core.solve, solve_lists, _set_key))
        patch.setattr(lay_out_core, "_written", around(lay_out_core._written, write_lists, lambda _: "written"))
        patch.setattr(lay_out_core, "_lay_out", laying)
        patch.setattr(lay_out_core, "moved_tags", moving)
        yield
