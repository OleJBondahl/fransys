"""The one registry of build results a test reaches (FIELD-GATE-MODULE-BUILDS), as a pytest plugin.

Two producers feed `LOG`: the factory's `listeners` on every `built()` return (hit, load, miss or fresh) and, in a field-case
session, the `pipeline.build` monitor. A module-scoped fixture's slice is kept in `OWNED` until it is torn down, so every
test that names the fixture reaches its results, not the first test only. `reached` is the one read of the registry."""

from typing import Any
lazy from collections.abc import Generator

import _factory
import pytest

Obj = Any  # a build result and a corpus build have no public type to name here
LOG: list[Obj] = []  # every result this test's setup and call produced or fetched, in order
OWNED: dict[Any, list[Obj]] = {}  # a live module-scoped fixture -> the results its setup produced or fetched


def _hear(result: Obj, _key: str) -> None:
    """The factory's listener: the gate takes every result and ignores the key."""
    LOG.append(result)


def pytest_configure() -> None:
    """Register the listener once per session."""
    _factory.listeners.append(_hear)


def pytest_unconfigure() -> None:
    """Remove the listener with the session."""
    _factory.listeners.remove(_hear)


@pytest.hookimpl(tryfirst=True, wrapper=True)
def pytest_runtest_setup() -> Generator[None, object, object]:
    """Start each test with an empty log; fixtures set up after this one fill it."""
    LOG.clear()
    return (yield)


@pytest.hookimpl(wrapper=True)
def pytest_fixture_setup(fixturedef: pytest.FixtureDef[Any]) -> Generator[None, object, object]:
    """A module-scoped fixture keeps what its setup produced, for every later test that names it."""
    mark = len(LOG)
    value = yield
    if fixturedef.scope == "module":
        OWNED[fixturedef] = LOG[mark:]
    return value


def pytest_fixture_post_finalizer(fixturedef: pytest.FixtureDef[Any]) -> None:
    """The fixture is gone: so are its results."""
    OWNED.pop(fixturedef, None)


def reached(item: pytest.Item) -> list[Obj]:
    """The results of this test, once each by identity: its own log and the slice of each module fixture it names."""
    names = set(getattr(item, "fixturenames", ()))
    found = [*LOG, *(r for d, rs in OWNED.items() if d.argname in names for r in rs)]
    return list({id(r): r for r in found}.values())
