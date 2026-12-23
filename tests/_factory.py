"""The build factory: the one door of every test build (TSR-FACTORY-1, designer R1 BUILD-FACTORY).

`built(*drafts, settings=, releases=)` is `fr.build` behind an in-process dict and the disk store; `fresh=True` builds anew.
It tells each listener the `fr.BuildResult`s a request made with their input keys, and refuses an ask under a held patch.
"""

import functools
import hashlib
import json
import os
import sys
import time
from contextlib import AbstractContextManager, nullcontext
from typing import Any, NamedTuple, cast, overload
lazy from collections.abc import Callable

import fransys as fr
import patch_key
from _factory_store import REGISTER_FILE, Entry, Tape, directory, entry_key, stored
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


class Build(NamedTuple):
    """One shared build, named: SHARED-BUILD-REGISTER (SUITE-CUT S9). Its size, CPU and readers are measured by a run, never typed."""

    name: str
    matches: tuple[Obj, ...]  # the leading part of the builder identity the door sees: a `folded` (module, qualname) or a corpus `(name,)`


class Ask(NamedTuple):
    """One ask of the door as the register hears it: the entry it resolves to (None: unnamed), who asked and what the build measured."""

    name: str | None
    builder: str
    reader: str  # the test file of `PYTEST_CURRENT_TEST` when the ask came; a module fixture's ask names the module's first test
    pages: int
    items: int
    cpu_s: float
    expected: int = 0  # the results this ask owes the listeners: its tape, 0 if it raised (its error row is `_raised`'s) or an outer ask tells it


REGISTER: tuple[Build, ...] = (
    # S10 first entries (R4809, R4847); each reader was seen by the listener in a local run of its file.
    Build("corpus ship", ("ship",)),  # read by corpus_drawing_invariants, unit_scope_prints_every_set, rule_rank_invariance
    Build("corpus mcc", ("mcc",)),  # read by corpus_drawing_invariants, rule_rank_invariance, page_nav, unit_scope_prints_every_set, port_line_cards
    Build("corpus machine_panel", ("machine_panel",)),  # the 762-item page set: ratchets, rank invariance, unit scope, port_line_cards
    Build("corpus panel_di16p", ("panel_di16p",)),
    Build("corpus distribution_board", ("distribution_board",)),
    Build("corpus remote_io", ("remote_io",)),
    Build("corpus skid", ("skid",)),
    Build("corpus distribution_board_large", ("distribution_board_large",)),  # cut_stub_both_halves
    Build("corpus skid_v64_m6", ("skid_v64_m6",)),  # placement_solve_counts
    Build("corpus skid_v48_m6", ("skid_v48_m6",)),
    Build("corpus ratchets: built per case", ("tests.test_corpus_drawing_invariants", "_built")),
    Build("gang: lane clearings caught while built", ("tests.test_corpus_drawing_invariants", "_gang_clears")),
    Build("rail text: one supply-named PLC page", ("tests.test_corpus_drawing_invariants", "_rail_text_build")),
    Build("rank invariance: solved per case", ("tests.test_rule_rank_invariance", "_solved")),
    Build("rank invariance: id-renamed salts", ("tests.test_rule_rank_invariance", "_salted")),
    Build("no wires meet: routed per case", ("packages.fransys-model.tests.derive.test_no_wires_meet", "_routed")),
    Build("relay bank of N", ("bank",)),  # ring_cases.bank_model: ring, drawn_netlist, drawing_invariants and the el tests
)
ASKS: list[Ask] = []  # this process's asks; each is also a line of the store directory's `register.jsonl` when a store stands
patch_key.install()


class PatchedBuildError(RuntimeError):
    """A build was asked while a patch is held: a live `MonkeyPatch` or a spy of `watching()`."""


def ambient_salt() -> str:
    """The id namespace is not readable, but every id derives from it."""
    return make_id(Profile, ("salt",)).value


def salted(salt: str | None) -> AbstractContextManager[None]:
    """The one id-namespace door of a test: no salt for `None`, `""` and `"-"` (the unsalted build), else `id_namespace(salt)`."""
    return nullcontext() if salt in (None, "", "-") else id_namespace(salt)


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
    entry = None
    try:
        with salted(salt):
            row = hashlib.sha256(repr((builder, input_digest(drafts, settings, releases=releases), ambient_salt())).encode()).hexdigest()
            if fresh:
                entry = _run(make)
            else:
                # a child process of the run has no plugin, so its tape has no input key: it shares nothing through the store
                entry = _MEMO[row] = _MEMO.get(row) or (stored(entry_key(row), lambda: _run(make), label=repr(builder)) if listeners else _run(make))
    finally:
        _note_ask(builder, entry)  # an ask whose build raises still counts
    if _RUNNING:
        _RUNNING[-1].extend(entry.tape)  # asked inside another request: the outer one tells
    else:
        _tell(entry.tape)
    return entry.value


def named(builder: tuple[Obj, ...], register: tuple[Build, ...] | None = None) -> str | None:
    """The name of the entry BUILDER resolves to in REGISTER (or the one given), else None: an unnamed ask."""
    return next((b.name for b in (REGISTER if register is None else register) if builder[: len(b.matches)] == b.matches), None)


def unread(register: tuple[Build, ...], asks: list[Ask]) -> list[str]:
    """The entries of REGISTER no ask of ASKS resolved to: a build with no reader goes (S9)."""
    read = {ask.name for ask in asks}
    return [b.name for b in register if b.name not in read]


def unnamed(asks: list[Ask]) -> list[str]:
    """The builders of the asks that resolved to no entry, sorted: each is a shared build the register does not name yet."""
    return sorted({ask.builder for ask in asks if ask.name is None})


def reader() -> str:
    """The test file running now; "(collection)" for a build asked while pytest collects (a parametrize argument); else an error."""
    if "PYTEST_CURRENT_TEST" in os.environ:
        return os.environ["PYTEST_CURRENT_TEST"].split("::")[0]
    if "pytest" in sys.modules:
        return "(collection)"
    msg = "the door was asked outside a pytest run, so the register cannot name the reader: ask it from a test, a fixture or a collected module"
    raise RuntimeError(msg)


def _note_ask(builder: tuple[Obj, ...], entry: Entry | None) -> None:
    """Tell the register: the reader is the test running now, the size the drawn pages and symbols of the taped builds (none if it raised)."""
    drawings = [d for result, _ in entry.tape for d in result.drawings.values()] if entry else []
    asker = reader()
    owed = 0 if _RUNNING else (len(entry.tape) if entry else 0)
    ask = Ask(
        named(builder),
        repr(builder[:2]),
        asker,
        len(drawings),
        sum(len(getattr(d, "symbols", ())) for d in drawings),
        entry.cpu_s if entry else 0.0,
        owed,
    )
    ASKS.append(ask)
    if (where := directory()) is not None:
        with (where / REGISTER_FILE).open("a", encoding="utf-8") as lines:
            lines.write(json.dumps(ask._asdict()) + "\n")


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
        if not taped(result):
            note(result)  # a build outside every request is the test's own: its drawn pages are kept all the same
        return result

    taping.taping = True  # ty: ignore[missing-attribute] - a marker on our own function, copied outward by every later `functools.wraps`
    return taping


if not getattr(pipeline.build, "taping", False):
    vars(pipeline)["build"] = vars(fr)["build"] = _taping(pipeline.build)


def folded[**P, R](function: Callable[P, R]) -> Callable[P, R]:
    """FUNCTION behind the door: one value per call, keyed on its module, name and every argument (the `@cache` of a test builder)."""

    @functools.wraps(function)
    def call(*args: P.args, **kwargs: P.kwargs) -> R:
        name = (call.__module__, call.__qualname__, args, tuple(sorted(kwargs.items())))
        return cast("R", built(builder=name, make=lambda: function(*args, **kwargs)))

    return call


def _run(make: Callable[[], Obj]) -> Entry:
    _RUNNING.append([])
    began = time.process_time()
    try:
        return Entry(make(), _RUNNING[-1], time.process_time() - began)
    finally:
        _RUNNING.pop()


from _drawn_pages import note  # noqa: E402 - after the door's wrap of `fr.build`: `_drawn_pages` wraps over it, so the field gate's monitor sees corpus builds too
