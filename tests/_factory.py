"""The build factory: the one door of every test build (TSR-FACTORY-1, designer R1 BUILD-FACTORY).

`built(*drafts, settings=, releases=)` is `fr.build` behind an in-process dict and the disk store; `fresh=True` builds anew.
It tells each listener the `fr.BuildResult`s a request made with their input keys, and refuses an ask under a held patch.
"""

import functools
import hashlib
from contextlib import nullcontext
from typing import Any, overload
lazy from collections.abc import Callable

import fransys as fr
import patch_key
from _factory_store import Entry, Tape, entry_key, stored
from fransys import pipeline
from fransys.inputs import input_digest

from fransys_model.kernel import id_namespace, make_id
from fransys_model.layout import Profile

Obj = Any  # a value a builder returns and what a corpus build keeps beside it have no public type to name here
SPIES = [0]  # the `watching()` blocks open now; the corpus's `watching` counts itself in
listeners: list[
    Callable[[fr.BuildResult, str], None]
] = []  # each hears every build a request stands for (hit, load, miss or fresh) with its input key; the `_build_gate` plugin is the one
_RUNNING: list[Tape] = []  # the tapes of the requests running now, innermost last
_MEMO: dict[str, Entry] = {}
patch_key.install()


class PatchedBuildError(RuntimeError):
    """A build was asked while a patch is held: a live `MonkeyPatch` or a spy of `watching()`."""


def ambient_salt() -> str:
    """The id namespace is not readable, but every id derives from it."""
    return make_id(Profile, ("salt",)).value


@overload
def built(
    *drafts: Obj,
    settings: Obj = None,
    releases: Obj = None,
    builder: tuple[Obj, ...] = (),
    make: None = None,
    salt: str | None = None,
    fresh: bool = False,
) -> fr.BuildResult: ...
@overload
def built(
    *drafts: Obj,
    settings: Obj = None,
    releases: Obj = None,
    builder: tuple[Obj, ...] = (),
    make: Callable[[], Obj],
    salt: str | None = None,
    fresh: bool = False,
) -> Obj: ...
def built(  # noqa: PLR0913 - the factory's one door: inputs, builder identity, salt and freshness are each an own key part
    *drafts: Obj,
    settings: Obj = None,
    releases: Obj = None,
    builder: tuple[Obj, ...] = (),
    make: Callable[[], Obj] | None = None,
    salt: str | None = None,
    fresh: bool = False,
) -> Obj:
    """The build of DRAFTS (or MAKE, named by BUILDER), once per key; `fresh` builds again and keeps nothing."""
    if (SPIES[0] or patch_key.held()) and not fresh:
        msg = "a build asked under a held patch is not the build its key names: ask before patching, ask with `fresh=True`, or call `fr.build`"
        raise PatchedBuildError(msg)
    make = make or (lambda: fr.build(*drafts, settings=settings, releases=releases))
    with nullcontext() if salt is None else id_namespace(salt):
        row = hashlib.sha256(repr((builder, input_digest(drafts, settings, releases=releases), ambient_salt())).encode()).hexdigest()
        if fresh:
            value, tape = _run(make)
        elif row in _MEMO:
            value, tape = _MEMO[row]
        else:
            value, tape = _MEMO[row] = stored(entry_key(row), lambda: _run(make), label=repr(builder))
    if _RUNNING:
        _RUNNING[-1].extend(tape)  # asked inside another request: the outer one tells
    else:
        _tell(tape)
    return value


def taped(result: fr.BuildResult, key: str = "") -> bool:
    """File RESULT under the request running now; filing it again sets its input KEY. False outside a request."""
    if not _RUNNING:
        return False
    tape = _RUNNING[-1]
    if tape and tape[-1][0] is result:
        tape.pop()
    tape.append((result, key))
    return True


def _tell(tape: Tape) -> None:
    for result, key in tape:
        note(result)  # a load ran no `fr.build` here, so the drawn pages of this process do not hold it yet
        for listen in listeners:
            listen(result, key)


def _taping(build: Callable[..., fr.BuildResult]) -> Callable[..., fr.BuildResult]:
    @functools.wraps(build)
    def taping(*args: Obj, **kwargs: Obj) -> fr.BuildResult:
        result = build(*args, **kwargs)
        taped(result)
        return result

    taping.taping = True  # ty: ignore[missing-attribute] - a marker on our own function, copied outward by every later `functools.wraps`
    return taping


if not getattr(pipeline.build, "taping", False):
    vars(pipeline)["build"] = vars(fr)["build"] = _taping(pipeline.build)


def folded[**P](function: Callable[P, Obj]) -> Callable[P, Obj]:
    """FUNCTION behind the door: one value per call, keyed on its module, name and every argument (the `@cache` of a test builder)."""

    @functools.wraps(function)
    def call(*args: P.args, **kwargs: P.kwargs) -> Obj:
        name = (call.__module__, call.__qualname__, args, tuple(sorted(kwargs.items())))
        return built(builder=name, make=lambda: function(*args, **kwargs))

    return call


def _run(make: Callable[[], Obj]) -> Entry:
    _RUNNING.append([])
    try:
        return Entry(make(), _RUNNING[-1])
    finally:
        _RUNNING.pop()


from _drawn_pages import note  # noqa: E402 - after the door's wrap of `fr.build`: `_drawn_pages` wraps over it, so the field gate's monitor sees corpus builds too
