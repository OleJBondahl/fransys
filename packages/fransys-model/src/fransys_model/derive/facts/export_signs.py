"""The designation signs an export file name folds into the `ref_sign` (EXPORT-NAMES R2771, R2773)."""

import re

from fransys_model.derive.facts.house_settings import export_form_of
from fransys_model.vocab.designation_scheme import SCHEME
lazy from fransys_model.kernel import Model

__all__ = ["FILE_DROPPED", "NODE_DROPPED", "export_name_unfit", "file_name_unfit", "fold_signs", "name_key"]

# What each namespace's exports drop (R4090): a file or sheet name folds every designation sign; a net name (KiCad, CDP) folds
# what CDP drops except `+` and `-`, which stay as polarity.
FILE_DROPPED = re.compile("[" + re.escape(SCHEME.sign_characters()) + "]")
NODE_DROPPED = re.compile(r"[^A-Za-z0-9_+\-]")
_PATH_CHARACTER = re.compile(r'[<>:"|?*\x00-\x1f]')
_PATH_SEPARATOR = re.compile(r"[/\\]")
_DEVICE = re.compile(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])")


def fold_signs(model: Model, text: str) -> str:
    """`text` with each designation sign turned into the `ref_sign` of the export form."""
    sign = export_form_of(model).ref_sign
    return FILE_DROPPED.sub(lambda _match: sign, text)


def export_name_unfit(model: Model, text: str) -> str | None:
    """The first sign character of `text` that the export name would fold into the `ref_sign`, or None.

    The `ref_sign` itself is kept as it is: `P-1001` is fit, `P=1001` and `P+1` are not.
    raw input signs only; file names: file_name_unfit
    """
    sign = export_form_of(model).ref_sign
    return next((char for char in text if char != sign and FILE_DROPPED.fullmatch(char)), None)


def file_name_unfit(name: str) -> str | None:
    """Why Windows refuses `name`, a composed export file name, or None (R3922, R3931, R4256).

    Each path component is judged as Windows judges it: a union character, `.` or `..`, a trailing dot or space, a device name
    (the part before the first dot, so `CON.pdf` is refused and `CON-v1.1.pdf` is fit). A separator is refused last.
    """
    for part in _PATH_SEPARATOR.split(name):
        stem = part.split(".", 1)[0]
        if (found := _PATH_CHARACTER.search(part)) is not None:
            return f"the character {found.group()!r}"
        if part in {".", ".."} or part.endswith((".", " ")):
            return f"the component {part!r}, which ends in a dot or space"
        if _DEVICE.fullmatch(stem):
            return f"the device name {stem!r}"
    separator = _PATH_SEPARATOR.search(name)
    return f"the separator {separator.group()!r}" if separator else None


def name_key(model: Model, text: str, *, dropped: re.Pattern[str] = FILE_DROPPED, sign: str | None = None) -> str:
    """The key under which two names are one name: `text` with each `dropped` character turned into `sign`, then casefolded.

    The default is a file or sheet name: designation signs become the `ref_sign`. A net passes `NODE_DROPPED` and `sign="_"`.
    Two names with equal keys in one namespace are one name to Windows, macOS, KiCad and CDP.
    """
    return dropped.sub(lambda _match: sign or export_form_of(model).ref_sign, text).casefold()
