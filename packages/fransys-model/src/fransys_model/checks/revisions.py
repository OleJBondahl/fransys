"""Validator: revision history entries."""

import re
from typing import TYPE_CHECKING, Final
lazy from datetime import date

from fransys_model.derive.facts.house_settings import revision_form_of
from fransys_model.derive.facts.revision_label import revision_label
from fransys_model.derive.facts.revisions import current_revision, revision_history
from fransys_model.vocab.codes import finding
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import projects, revisions, unit_releases
lazy from fransys_model.kernel import Finding, findings_sorted

if TYPE_CHECKING:
    from fransys_model.kernel import Model

REVISION_AFTER_CURRENT: Final[str] = "REVISION_AFTER_CURRENT"
REVISION_CURRENT_MISSING: Final[str] = "REVISION_CURRENT_MISSING"
REVISION_DATE_FORMAT: Final[str] = "REVISION_DATE_FORMAT"
REVISION_INITIALS_MISSING: Final[str] = "REVISION_INITIALS_MISSING"

_DATE_LETTERS: Final = {"YYYY": "[0-9]{4}", "MM": "[0-9]{2}", "DD": "[0-9]{2}"}
_ADD_ENTRY: Final[str] = "add one with its date, text and author initials"


def _date_regex(pattern: str) -> re.Pattern[str]:
    """The regex of a date pattern: `YYYY`, `MM` and `DD` are digit groups, the rest literal."""
    parts = re.split("(YYYY|MM|DD)", pattern)
    return re.compile("".join(f"({_DATE_LETTERS[p]})" if p in _DATE_LETTERS else re.escape(p) for p in parts))


def _is_day(pattern: str, found: tuple[str, ...]) -> bool:
    """Whether the digit groups `found` of a `pattern` match name a day of the calendar."""
    parts = dict(zip(re.findall("YYYY|MM|DD", pattern), map(int, found), strict=True))
    try:
        date(parts.get("YYYY", 2000), parts.get("MM", 1), parts.get("DD", 1))  # 2000 is a leap year
    except ValueError:
        return False
    return True


def _current_missing(model: Model) -> list[Finding]:
    current = {(entry.release, entry.version, entry.revision) for entry in revisions(model).values()}
    form = revision_form_of(model)
    found = []
    # One finding per unit release record: its instances share it and its history.
    # Subject: the release's id.
    for release in unit_releases(model).values():
        if (release.id, release.version, release.revision) in current:
            continue
        message = f"{ref(release)}: its current revision has no Revision entry: {_ADD_ENTRY}"
        found.append(finding(REVISION_CURRENT_MISSING, (release.id,), message))
    for project in projects(model).values():
        if (None, project.version, project.revision) not in current:
            text = revision_label(form, project.version, project.revision)
            message = f"project's current revision {text} has no Revision entry: {_ADD_ENTRY}"
            found.append(finding(REVISION_CURRENT_MISSING, (project.id,), message))
    return found


def _date_format(model: Model) -> list[Finding]:
    form = revision_form_of(model)
    date_re = _date_regex(form.date_format)
    found = []
    for entry in revisions(model).values():
        match = date_re.fullmatch(entry.date)
        if match is None or not _is_day(form.date_format, match.groups()):
            text = revision_label(form, entry.version, entry.revision)
            message = f"revision {text}'s date {entry.date!r} is not {form.date_format}"
            found.append(finding(REVISION_DATE_FORMAT, (entry.id,), message))
    return found


def _after_current(model: Model) -> list[Finding]:
    """An entry higher than the current revision that also stands after it in the history (R6835)."""
    form = revision_form_of(model)
    found = []
    for release in (None, *unit_releases(model)):
        current = current_revision(model, release)
        if current is None:  # `REVISION_CURRENT_MISSING` says it
            continue
        history = revision_history(model, release)
        limit = (current.version, current.revision)
        for entry in history[history.index(current) + 1 :]:
            if (entry.version, entry.revision) > limit:
                text, now = revision_label(form, entry.version, entry.revision), revision_label(form, *limit)
                message = f"revision {text} is later than the current revision {now}: make it the current one or delete the entry"
                found.append(finding(REVISION_AFTER_CURRENT, (entry.id,), message))
    return found


def _initials_missing(model: Model) -> list[Finding]:
    form = revision_form_of(model)
    if not form.initials_required:
        return []
    found = []
    for entry in revisions(model).values():
        if entry.created == "":
            text = revision_label(form, entry.version, entry.revision)
            message = f"revision {text} has no created initials"
            found.append(finding(REVISION_INITIALS_MISSING, (entry.id,), message))
    return found


def check_revisions(model: Model) -> tuple[Finding, ...]:
    """Check the revision history against `UnitRelease` and `Project` revisions.

    `REVISION_AFTER_CURRENT`, `_CURRENT_MISSING`, `_DATE_FORMAT`, `_INITIALS_MISSING`: all `ERROR`.
    A missing current revision: no title block date; sorted by `(code, subjects, message)`.
    """
    found = [
        *_after_current(model),
        *_current_missing(model),
        *_date_format(model),
        *_initials_missing(model),
    ]
    return findings_sorted(found)
