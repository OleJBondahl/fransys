"""The path arguments, and an output folder's list file: what `write` puts in the folder and takes out."""

import warnings
from pathlib import Path, PurePosixPath, PureWindowsPath
lazy from collections.abc import Mapping

from .errors import FransysError

LIST_FILE = ".fransys-written"
_SUFFIXES = frozenset({".csv", ".dxf", ".html", ".json", ".pdf", ".svg", ".xlsx", ".xml"})  # what `write` writes


def path(value: object, arg: str) -> Path:
    """`value` as the path argument `arg`; a `str` is refused, not converted."""
    if not isinstance(value, Path):
        msg = f"{arg} takes a pathlib.Path, not {type(value).__name__}"
        raise FransysError(msg)
    return value


def folder(value: object, arg: str, *, existing: bool = False) -> None:
    """Refuse an `arg` that is no folder path; `existing=` also refuses a missing folder."""
    found = path(value, arg)
    if found.is_file() or (existing and not found.is_dir()):
        msg = f"{arg} {found} is not a folder"
        raise FransysError(msg)


def folders(**given: object) -> None:
    """`folder` for each optional folder argument that is given."""
    for arg, value in given.items():
        if value is not None:
            folder(value, arg)


def inside(name: str) -> bool:
    """Whether `name` is a relative path that stays in its folder, on POSIX and Windows rules."""
    return all(bool(p.parts) and not p.anchor and ".." not in p.parts for p in (PurePosixPath(name), PureWindowsPath(name)))


def put(target: Path, data: bytes) -> None:
    """Write `data` to `target`, making `data/` when it is the first file there."""
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def replace(out_dir: Path, sets: list[dict[str, bytes]], dirs: tuple[str, ...]) -> tuple[Path, ...]:
    """Delete what the folder's list names, then write the new list and `sets`; their paths, each set sorted.

    With no list nothing is deleted, and one warning names the other export-like files.
    Every refusal comes before the first delete.
    """
    exports = {name: data for one in sets for name, data in one.items()}
    listed = _listed(out_dir)
    others = _others(out_dir, exports, dirs) if listed is None else []
    if listed is not None:
        _refuse(out_dir, set(listed), exports)
        _delete(out_dir, listed)
    put(out_dir / LIST_FILE, "".join(f"{name}\n" for name in sorted(exports)).encode("utf-8"))
    for name, data in exports.items():
        put(out_dir / name, data)
    if others:
        msg = f"{out_dir} holds export-like files this write() did not make: {', '.join(others)}. Delete the ones you did not make by hand."
        warnings.warn(msg, UserWarning, stacklevel=3)
    return tuple(path for one in sets for path in sorted(out_dir / name for name in one))


def remove(out_dir: Path) -> None:
    """Delete the listed files and the list; with no list, or a list leaving the folder, delete nothing."""
    listed = _listed(out_dir)
    if listed is not None and all(map(inside, listed)):
        _delete(out_dir, listed)
        (out_dir / LIST_FILE).unlink()


def _listed(out_dir: Path) -> list[str] | None:
    file = out_dir / LIST_FILE
    return file.read_text(encoding="utf-8").splitlines() if file.is_file() else None


def _refuse(out_dir: Path, listed: set[str], exports: Mapping[str, bytes]) -> None:
    """Refuse a listed line that leaves the folder, and a target that is there and not listed."""
    for line in listed:
        if not inside(line):
            msg = f"{out_dir / LIST_FILE} names {line!r}, outside the output folder: delete the list file"
            raise FransysError(msg)
    for name in exports:
        if name not in listed and (out_dir / name).exists():
            msg = f"{out_dir / name} is not a file write() made: move or delete it"
            raise FransysError(msg)


def _others(out_dir: Path, exports: Mapping[str, bytes], dirs: tuple[str, ...]) -> list[str]:
    """The top-level, `dirs` and `units/` files with a suffix `write` writes that are not in `exports`."""
    found = (*out_dir.glob("*"), *(f for d in dirs for f in (out_dir / d).glob("*")), *(out_dir / "units").rglob("*"))
    names = {f.relative_to(out_dir).as_posix() for f in found if f.suffix in _SUFFIXES and not f.name.startswith(".") and f.is_file()}
    return sorted(names - exports.keys())


def _delete(out_dir: Path, listed: list[str]) -> None:
    """Delete the listed files, then each folder below `out_dir` that this emptied."""
    for name in listed:
        target = out_dir / name
        if target.is_file():
            target.unlink()
        for parent in target.parents:
            if parent == out_dir or parent.is_symlink() or not parent.is_dir() or any(parent.iterdir()):
                break
            parent.rmdir()
