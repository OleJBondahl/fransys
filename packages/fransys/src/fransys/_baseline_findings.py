"""What a stored baseline says: `BASELINE_DIFFERS`, `BASELINE_RULES_MOVED_*`, `BASELINE_TOO_OLD`.

`release` (nested units) and `verify` share them; the listing is compared under the rules of
the `fransys` release that cut it (LS2, LS3, model-0289), never under today's by default.
"""

from typing import TYPE_CHECKING, cast

from fransys_model.derive import baseline, revision_text

from ._baseline_cause import sections_text
from ._codes import finding
from ._release_reader import has_manifest, stored_fransys_version

if TYPE_CHECKING:
    from fransys_model.derive.baseline import Listing
    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.vocab import Unit as ModelUnit

    from ._release_checks import _ReleaseTarget


def _finding(code: str, unit: Id[ModelUnit] | None, message: str) -> Finding:
    return finding(code, (unit,) if unit is not None else (), message)


def _too_old(unit: Id[ModelUnit] | None, label: str, version: str | None) -> Finding:
    """`BASELINE_TOO_OLD`: the stored baseline's rules are unknown; never compared under today's."""
    cut = "its manifest records no fransys version" if version is None else f"it was cut by fransys {version}"
    return _finding(
        "BASELINE_TOO_OLD",
        unit,
        f"{label} cannot be verified: {cut}; cut a new revision with fr.release; the old revision stays as released",
    )


def _moved(
    status: baseline.ListingStatus,
    unit: Id[ModelUnit] | None,
    label: str,
    version: str | None,
    *,
    nested: bool,
) -> Finding:
    """`BASELINE_RULES_MOVED_*`, or `BASELINE_ROWS_UNCHECKED_*` when rows could not be rebuilt.

    `nested` makes it an `ERROR`: `release` refuses until `fr.rebaseline` re-cuts the baseline.
    """
    cut = f"{label} was released by fransys {version}"
    if status.state == "rules_moved":
        code = "BASELINE_RULES_MOVED_REFUSED" if nested else "BASELINE_RULES_MOVED_NOTE"
        unchanged = "the rows it stored are unchanged" if status.facts_unlisted else "its content is unchanged"
        text = f"{cut}; {unchanged}, and {status.moved_in} changed how it prints"
    else:
        code = "BASELINE_ROWS_UNCHECKED_REFUSED" if nested else "BASELINE_ROWS_UNCHECKED_NOTE"
        text = (
            f"{cut}; {status.unchecked} rows hold a contact block numbered before the holder rule "
            f"of fransys {status.moved_in}, which today's numbering cannot print, and were not "
            "compared; the other rows are unchanged"
        )
    if status.facts_unlisted:
        text += "; the release stored no facts, so they and the nested units' designations were not compared: check them before fr.rebaseline"
    first = "; run fr.rebaseline first" if nested else ""
    return _finding(code, unit, text + first)


def status_findings(
    status: baseline.ListingStatus,
    unit: Id[ModelUnit] | None,
    release: _ReleaseTarget,
    *,
    nested: bool,
) -> tuple[Finding, ...]:
    """What a `listing_status` says about `unit`'s stored listing: `()` when it is the same.

    `nested` is `release`'s subtree check: a moved rule or an unchecked row is an `ERROR` there,
    an `INFO` from `verify`. No manifest is not `too_old`.
    """
    version = stored_fransys_version(release.path)
    label = f"{release.name} {revision_text(release.version, release.revision)}"
    if status.state == "same":
        return ()
    if status.state == "too_old":
        return (_too_old(unit, label, version),) if has_manifest(release.path) else ()
    if status.state in ("rules_moved", "rows_unchecked"):
        return (_moved(status, unit, label, version, nested=nested),)
    sections = sections_text(cast("Listing", status.against), cast("Listing", status.compared))
    return (
        _finding(
            "BASELINE_DIFFERS",
            unit,
            f"{label} differs from its released baseline in: {sections}",
        ),
    )


def baseline_findings(
    model: Model,
    unit: Id[ModelUnit] | None,
    release: _ReleaseTarget,
    stored_text: str,
    *,
    nested: bool,
) -> tuple[Finding, ...]:
    """What `stored_text` says about `unit`'s fresh listing: `()` when it holds.

    `stored_text` is not `None`.
    """
    version = stored_fransys_version(release.path)
    status = baseline.listing_status(stored_text, model, unit, version or "")
    return status_findings(status, unit, release, nested=nested)
