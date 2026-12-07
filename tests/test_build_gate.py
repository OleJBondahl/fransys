"""The field-case ERROR gate checks every build a test reaches: a module fixture's, a factory hit's and a fresh one (FIELD-GATE-MODULE-BUILDS).

Each case runs a tiny pytest session on the field-case conftest text, so the gate is proved on the hooks themselves."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
PLUGIN = ("-p", "_build_gate")
HEAD = """
from types import SimpleNamespace
import _factory
import pytest
from _expected_codes import DECLARED, expect_codes


def stub(tag):
    err = SimpleNamespace(code="X_ERR", severity=SimpleNamespace(name="ERROR"))
    made = SimpleNamespace(model=SimpleNamespace(digest=tag), findings=(err,), page_svgs={}, drawings={})
    _factory.taped(made)  # the door tells only the builds a request tapes
    return made
"""


def failed(tmp_path: Path, source: str) -> set[str]:
    """The test names that fail when SOURCE runs under the field-case conftest."""
    (tmp_path / "conftest.py").write_text((TESTS / "field_cases" / "conftest.py").read_text("utf-8"), "utf-8")
    (tmp_path / "test_case.py").write_text(HEAD + source, "utf-8")
    (tmp_path / "pytest.ini").write_text("[pytest]\n", "utf-8")
    env = {**os.environ, "PYTHONPATH": str(TESTS), "FRANSYS_BUILD_STORE": "off"}
    run = subprocess.run(  # noqa: S603 - the interpreter running this test
        [sys.executable, "-m", "pytest", *PLUGIN, "-p", "no:cacheprovider", "-q", "-rf", "-c", "pytest.ini", "test_case.py"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    names = {line.split("::")[1].split(" ")[0] for line in run.stdout.splitlines() if line.startswith("FAILED ")}
    assert run.returncode in {0, 1}, run.stdout + run.stderr
    return names


def test_a_module_fixture_build_is_checked_by_every_test_that_uses_it(tmp_path: Path):
    source = """
@pytest.fixture(scope="module")
def result():
    return _factory.built(builder=("module", 1), make=lambda: stub("m"))


def test_one(result):
    DECLARED.add("X_ERR")


def test_two(result):
    pass


def test_three():
    pass
"""
    assert failed(tmp_path, source) == {"test_two"}


def test_a_factory_hit_is_checked_in_the_test_that_asks(tmp_path: Path):
    source = """
def test_one():
    _factory.built(builder=("hit", 1), make=lambda: stub("h"))
    DECLARED.add("X_ERR")


def test_two():
    _factory.built(builder=("hit", 1), make=lambda: stub("h"))
"""
    assert failed(tmp_path, source) == {"test_two"}


def test_a_folded_value_that_is_no_build_has_its_build_checked_on_a_hit(tmp_path: Path):
    source = """
def test_one():
    _factory.built(builder=("tuple", 1), make=lambda: (stub("t"), 1))
    DECLARED.add("X_ERR")


def test_two():
    _factory.built(builder=("tuple", 1), make=lambda: (stub("t"), 1))
"""
    assert failed(tmp_path, source) == {"test_two"}


def test_a_fresh_build_is_checked(tmp_path: Path):
    source = """
def test_one():
    _factory.built(builder=("fresh", 1), make=lambda: stub("f"), fresh=True)
"""
    assert failed(tmp_path, source) == {"test_one"}


def test_declared_codes_pass_in_every_test(tmp_path: Path):
    source = """
@pytest.fixture(scope="module")
def result():
    return _factory.built(builder=("ok", 1), make=lambda: stub("o"))


def test_one(result):
    DECLARED.add("X_ERR")


def test_two(result):
    DECLARED.add("X_ERR")
"""
    assert failed(tmp_path, source) == set()


def test_a_result_reached_twice_is_one_result(tmp_path: Path):
    source = """
@pytest.fixture(scope="module")
def result():
    return _factory.built(builder=("same", 1), make=lambda: stub("s"))


def test_one(result):
    assert _factory.built(builder=("same", 1), make=lambda: stub("s")) is result
    DECLARED.add("X_ERR")
"""
    assert failed(tmp_path, source) == set()


def test_a_refused_code_in_a_module_fixture_build_fails_every_test_that_uses_it(tmp_path: Path):
    """The root conftest's refusal guard reads the same registry; its conftest only applies below the repository root."""
    case = ROOT / ".fransys" / f"gate-{tmp_path.name}"
    case.mkdir(parents=True)
    try:
        (case / "test_case.py").write_text(
            HEAD.replace("X_ERR", "MATES_DISABLED")
            + """
@pytest.fixture(scope="module")
def result():
    return _factory.built(builder=("refused", 1), make=lambda: stub("r"))


def test_one(result):
    expect_codes(result, "MATES_DISABLED")


def test_two(result):
    pass
""",
            "utf-8",
        )
        run = subprocess.run(  # noqa: S603 - the interpreter running this test
            [sys.executable, "-m", "pytest", "-o", "addopts=", "-p", "no:cacheprovider", "-q", "-rf", str(case / "test_case.py")],
            cwd=ROOT,
            env={**os.environ, "PYTHONPATH": str(TESTS), "FRANSYS_BUILD_STORE": "off"},
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        shutil.rmtree(case)
    assert [line.split("::")[1].split(" ")[0] for line in run.stdout.splitlines() if line.startswith("FAILED ")] == ["test_two"], run.stdout
