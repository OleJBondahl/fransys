"""INPUT-VALUES: a bad value is refused where the user writes it, a bad history at build."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from author_library import with_house
from fransys_author import AuthorError
from fransys_author.surface import TerminalStrip, design, unit

from fransys_model.checks.revisions import check_revisions
from fransys_model.kernel import Draft, freeze, merge


class _Io(NamedTuple):
    x1: TerminalStrip


@unit("u", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
def _board(d: Any) -> _Io:
    return _Io(d.terminal_strip("X1", "TEST-TERM", 3, interface=(1,)))


def _relay(d: Any, **kw: Any) -> Any:
    return d.device("K1", "TEST-RLY-2CO", **kw)


def _psu(d: Any, voltage: object) -> None:
    pins = d.device("E1", None, external=True, terminals=("p", "m"))
    d.dc_supply("p", plus=pins.p, minus=pins.m, voltage=voltage)


def _wired(d: Any, wire: Any) -> None:
    x1, m1 = d.terminal_strip("X1", "TEST-TERM", 1), d.device("M1", "TEST-MOTOR-3P")
    fr.series(x1[1], m1.load.U, wire=wire)


BAD = [
    ("volts", lambda d, _: _psu(d, "abc"), "voltage= 'abc' is not a number"),
    ("source volts", lambda d, _: d.dc_supply("p", d.device("G1", "PSU-NOV"), voltage="abc"), "voltage= 'abc' is not a number"),
    ("wire", lambda d, _: _wired(d, ("BU", -1)), "wire= size must be above 0, got -1"),
    ("row", lambda _, o: design(o.library, wiring={fr.DC_SUPPLY: ("BK", 0)}), "wire= size must be above 0, got 0"),
    ("no size", lambda d, _: _wired(d, "thick"), "wire= size 'thick' is not a number"),
    ("length", lambda d, _: d.cable("W1", "TEST-CBL-3", length_m=-5), "length_m must be above 0, got -5"),
    ("count", lambda d, _: d.terminal_strip("X1", "TEST-TERM", count=0), "count must be a whole number from 1, got 0"),
    ("position", lambda d, _: _relay(d, position=-1), "position must be a whole number from 0, got -1"),
    ("terminals", lambda d, _: d.device("E1", None, external=True, terminals="AB"), "terminals= takes a tuple of names, not the text 'AB'"),
    ("interface", lambda d, _: _relay(d, interface=("",)), "a name in interface= must not be empty"),
    ("name", lambda d, _: _relay(d, name=" "), "name= must not be empty"),
    ("title", lambda d, _: d.project(title="", number="P", customer="c", revision=1, author="a"), "title must not be empty"),
    ("history", lambda d, _: d.revision(1, date="2026-01-01", text=" ", created="AB"), "revision text must not be empty"),
    ("parent", lambda d, o: _relay(d, parent=_relay(o)), "d.device parent= belongs to another design"),
    ("cable parent", lambda d, o: d.cable("W1", "TEST-CBL-3", parent=_relay(o)), "d.cable parent= belongs to another design"),
    ("mounted on", lambda d, o: _relay(d, mounted_on=_relay(o)), "d.device mounted_on= belongs to another design"),
    ("strip part", lambda d, _: d.terminal_strip("X1", "TEST-RLY-2CO", 1), "is not a terminal part"),
    ("unused", lambda d, _: d.unused(d.add(_board, "A1").x1[2]), "is no interface point of its unit"),
]


@pytest.mark.parametrize(("bad", "message"), [c[1:] for c in BAD], ids=[c[0] for c in BAD])
def test_a_bad_value_is_refused_at_the_call(lib: Draft, bad: Any, message: str) -> None:
    with pytest.raises(AuthorError, match=message):
        bad(design(lib), design(lib))


@pytest.mark.parametrize(
    ("date", "code"),
    [("2026-13-45", "REVISION_DATE_FORMAT"), ("2026-02-28", None)],
)
def test_a_date_that_names_no_calendar_day_is_a_finding(lib: Draft, date: str, code: str | None) -> None:
    d = design(lib)
    d.revision(1, date=date, text="t", created="AB")
    found = [f.code for f in check_revisions(with_house(freeze(merge(lib, d.draft()))))]
    assert found == ([] if code is None else [code])


@pytest.mark.parametrize(("date", "codes"), [("2025-12-31", []), ("2026-01-02", ["REVISION_AFTER_CURRENT"])])
def test_a_higher_entry_dated_after_the_current_revision_is_a_finding(lib: Draft, date: str, codes: list[str]) -> None:
    d = design(lib)
    d.project(title="t", number="P", customer="c", revision=3, author="a")
    d.revision(3, date="2026-01-01", text="t", created="AB")
    d.revision(1, version=2, date=date, text="t", created="AB")
    found = [f.code for f in check_revisions(with_house(freeze(merge(lib, d.draft()))))]
    assert found == codes
