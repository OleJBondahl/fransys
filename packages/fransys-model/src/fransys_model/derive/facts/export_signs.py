"""The designation signs an export file name folds into the `ref_sign` (EXPORT-NAMES R2771, R2773)."""

import re

from fransys_model.derive.facts.house_settings import export_form_of
from fransys_model.vocab.designation_scheme import DESIGNATION_SCHEME
lazy from fransys_model.kernel import Model

__all__ = ["FILE_DROPPED", "NET_DROPPED", "export_name_unfit", "fold_signs", "name_key"]

# What each namespace's exports drop (R4090): a file or sheet name folds every designation sign; a net name (KiCad, CDP) folds
# what CDP drops except `+` and `-`, which stay as polarity.
FILE_DROPPED = re.compile("[" + re.escape(DESIGNATION_SCHEME.sign_characters()) + "]")
NET_DROPPED = re.compile(r"[^A-Za-z0-9_+\-]")
_REF_SPECIAL = FILE_DROPPED


def fold_signs(model: Model, text: str) -> str:
    """`text` with each designation sign turned into the `ref_sign` of the export form."""
    sign = export_form_of(model).ref_sign
    return _REF_SPECIAL.sub(lambda _match: sign, text)


def export_name_unfit(model: Model, text: str) -> str | None:
    """The first sign character of `text` that the export name would fold into the `ref_sign`, or None.

    The `ref_sign` itself is kept as it is: `P-1001` is fit, `P=1001` and `P+1` are not.
    """
    sign = export_form_of(model).ref_sign
    return next((char for char in text if char != sign and _REF_SPECIAL.fullmatch(char)), None)


def name_key(model: Model, text: str, *, dropped: re.Pattern[str] = FILE_DROPPED, sign: str | None = None) -> str:
    """The key under which two names are one name: `text` with each `dropped` character turned into `sign`, then casefolded.

    The default is a file or sheet name: designation signs become the `ref_sign`. A net passes `NET_DROPPED` and `sign="_"`.
    Two names with equal keys in one namespace are one name to Windows, macOS, KiCad and CDP.
    """
    return dropped.sub(lambda _match: sign or export_form_of(model).ref_sign, text).casefold()
