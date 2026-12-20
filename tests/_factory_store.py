"""The build store, the factory's disk level: one build per key, shared by the workers of one pytest run (BUILD-STORE R3086).

The key is a sha256 over every tracked source file and the factory's key parts. One worker builds under a lock file; the others load.
A load recomputes the entry's digest and raises on a mismatch. `FRANSYS_BUILD_STORE=off` turns the store off.
"""

import copyreg
import functools
import hashlib
import io
import os
import pickle
import shutil
import subprocess
import time
import warnings
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Callable

    import pytest

Obj = Any  # a build, its spies and its pickles have no public type to name here
ENV = "FRANSYS_BUILD_STORE"  # the store directory; `off` turns the store off
ROOT = Path(__file__).resolve().parents[1]
TREES = ("packages/*/src", "examples")  # the source trees; the corpus adds its own through `source_key(trees)` (placement_corpus.run)
REGISTER_FILE = "register.jsonl"  # one line per ask of the run, appended by every worker (tests/_factory.py `_note_ask`)
LAST_RUN = "shared-build-register-last.jsonl"  # the last run's lines
WAIT_SECONDS = 900  # a lock older than this is a dead builder: raise, never build beside it
STORE_PREFIX = "build-store-"  # the run's store directory is `<prefix><pid>` under `.fransys/`

_MADE: list[Path] = []  # the directory this process made


class StoreMismatchError(RuntimeError):
    """A stored entry does not hash to the digest kept beside it."""


@functools.cache
def source_key(trees: tuple[str, ...] = TREES) -> str:
    """sha256 over the path and bytes of every tracked file of TREES, once per process and tree set."""
    names = subprocess.run(["git", "ls-files", "-z", "--", *trees], cwd=ROOT, capture_output=True, check=True).stdout  # noqa: S603, S607 - fixed git call
    hasher = hashlib.sha256()
    for name in sorted(filter(None, names.split(b"\0"))):
        hasher.update(name + b"\0" + (ROOT / name.decode()).read_bytes() + b"\0")
    return hasher.hexdigest()


def entry_key(*parts: Obj) -> str:
    """The key of one stored build: the source key and the reprs of PARTS."""
    return hashlib.sha256("\0".join((source_key(), *map(repr, parts))).encode()).hexdigest()


Tape = list[tuple[Obj, str]]  # the `fr.BuildResult`s a request made, each with its input key, in build order


class Entry(NamedTuple):
    """What the door keeps of a request: its value and its tape, in one pickle so the value is the object the tape holds."""

    value: Obj
    tape: Tape
    cpu_s: float = 0.0  # the process CPU the miss spent building it (SHARED-BUILD-REGISTER, R4847 2b)


def result_digest(entry: Obj, blob: bytes | None = None) -> str:
    """The digest of a stored ENTRY: the model digest, findings and pages' SVG text of every taped build, and the sha256 of its pickle BLOB.

    A value that is itself a taped build adds no BLOB hash, so a load proves its content, not its bytes. Anything else digests as its BLOB's sha256.
    """
    whole = hashlib.sha256(dumps(entry) if blob is None else blob).hexdigest()
    if not isinstance(entry, Entry):
        return whole
    builds = [r for r, _ in entry.tape]
    text = repr([(r.model.digest, r.findings, sorted(r.page_svgs.items())) for r in builds])
    return hashlib.sha256((text + ("" if any(entry.value is r for r in builds) else whole)).encode()).hexdigest()


def _proxy(items: dict[Obj, Obj]) -> MappingProxyType[Obj, Obj]:
    return MappingProxyType(items)


def dumps(obj: Obj) -> bytes:
    """A pickle of `obj` that carries a mappingproxy as the dict it views."""
    out = io.BytesIO()
    pickler = pickle.Pickler(out, protocol=pickle.HIGHEST_PROTOCOL)
    pickler.dispatch_table = copyreg.dispatch_table.copy()
    pickler.dispatch_table[MappingProxyType] = lambda proxy: (_proxy, (dict(proxy),))
    pickler.dump(obj)
    return out.getvalue()


def directory() -> Path | None:
    """The store directory of this run, or None when the store is off or no run made one."""
    where = os.environ.get(ENV, "")
    return None if where in ("", "off") else Path(where)


def load(path: Path) -> Obj:
    """The entry at PATH, checked against the digest beside it; a mismatch raises."""
    blob = path.read_bytes()
    obj = pickle.loads(blob)  # noqa: S301 - the store holds only this run's own pickles
    want = path.with_suffix(".sha").read_text("utf-8")
    got = result_digest(obj, blob)
    if got != want:
        msg = f"stored build {path.name} hashes to {got}, not the {want} stored beside it"
        raise StoreMismatchError(msg)
    return obj


def _pickled(built: Obj, label: str) -> bytes:
    try:
        return dumps(built)
    except (pickle.PicklingError, TypeError, AttributeError) as error:
        msg = f"the value of {label} does not pickle ({error}); the store takes only picklable values: make the builder return plain data"
        raise TypeError(msg) from error


def stored(key: str, make: Callable[[], Obj], where: Path | None = None, *, label: str) -> Obj:
    """The build of KEY (named LABEL in an error): loaded when an entry stands, else built by the one lock holder, the others waiting."""
    where = where or directory()
    if where is None:
        return make()
    path, lock = where / f"{key}.pkl", where / f"{key}.lock"
    deadline = time.monotonic() + WAIT_SECONDS
    while not path.exists():
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
        except FileExistsError:
            if time.monotonic() > deadline:
                msg = f"the build store waited {WAIT_SECONDS} s for {lock.name}"
                raise TimeoutError(msg) from None
            time.sleep(0.05)
            continue
        try:
            if not path.exists():
                built = make()
                blob = _pickled(built, label)
                path.with_suffix(".sha").write_text(result_digest(built, blob), "utf-8")
                path.with_suffix(".tmp").write_bytes(blob)
                path.with_suffix(".tmp").replace(path)
        finally:
            lock.unlink()
    return load(path)


def _alive(pid: int) -> bool:
    """Whether PID names a live process; another user's live process counts as alive."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def _remove(where: Path) -> None:
    """Delete WHERE; one that cannot go is named in a warning with its fix, and the run goes on."""
    try:
        shutil.rmtree(where)
    except OSError as error:
        msg = f"could not remove the build store {where}: {error}; remove it by hand: `just scratch-rm --apply {where}`"
        warnings.warn(msg, RuntimeWarning, stacklevel=2)


def reap(root: Path) -> None:
    """Delete the store directories under ROOT whose process is gone: a crash or a kill skips pytest_unconfigure."""
    for where in root.glob(f"{STORE_PREFIX}*"):
        pid = where.name.removeprefix(STORE_PREFIX)
        if pid.isdigit() and not _alive(int(pid)):
            _remove(where)


def pytest_configure(config: pytest.Config) -> None:
    """Plugin: the controller (or a lone process) makes the run's store directory; workers inherit it."""
    if os.environ.get(ENV) or hasattr(config, "workerinput"):
        return
    reap(config.rootpath / ".fransys")
    where = config.rootpath / ".fransys" / f"{STORE_PREFIX}{os.getpid()}"
    if where.exists():  # our own pid names no store of ours yet: a dead process's leftover
        _remove(where)
    where.mkdir(parents=True, exist_ok=True)
    os.environ[ENV] = str(where)
    _MADE.append(where)


def pytest_unconfigure() -> None:
    """Plugin: keep the run's register lines beside its store, then delete the directory this run made."""
    for where in _MADE:
        if (asked := where / REGISTER_FILE).exists():
            shutil.copy(asked, where.parent / LAST_RUN)
        _remove(where)
        os.environ.pop(ENV, None)
    _MADE.clear()
