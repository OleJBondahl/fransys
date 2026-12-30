"""Facade `release` (baseline spec `docs/archive/specs/2026-09-23-baseline.md`, L1, L3, L4).

Builds one small design once (root CLAUDE.md's speed-work rule, a module fixture): a board
unit with its own boundary connector and internal wiring (`_board_unit`, similar shape to the
"""

import hashlib
import json
import shutil
import tomllib
from pathlib import Path

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _factory import built
from _model_build_cover import CABINET_PAGES, unit_document
from fransys_author.design import Design
from fransys_reports import changes_csv, changes_markdown

from fransys_model.derive import baseline, numbering_pins
from fransys_model.derive.unit_relative_key import unit_relative_key
from fransys_model.vocab.tables import projects


def _assert_no_errors(result):
    errors = [f for f in fr.check(result) if f.severity is fr.Severity.ERROR]
    assert errors == [], errors


def _refused(release):
    with pytest.raises(fr.BuildFailedError) as exc:
        release()
    return exc.value.findings


def _release_clean(result, into, unit):
    _assert_no_errors(result)
    return fr.release(result, into, unit=unit)


def _board_unit(s, *, wire_colour="BU", revision=1, version=1):
    """A minimal board unit: one boundary connector (`X1`) with a relay (`K1`) wired to it."""
    u = s.unit("baseline-board", version=version, revision=revision, interface="1")
    u.revision(revision, date="2026-09-26", text=f"Revision {revision}", created="OJB")
    grp = u.group("BRD", "I/O board")
    board = u.item("DEMO-PCB-IO", name="board", group=grp)
    x1 = u.item("DEMO-CONN-2P", designation="X1", parent=board, group=grp)
    k1 = u.item("DEMO-RLY-2CO-24", name="k1", parent=board, group=grp)
    wire = u.wiring(colour=wire_colour, cross_section="0.5")
    wire(x1[1], k1.fn("coil").A1)
    wire(x1[2], k1.fn("coil").A2)
    u.boundary(x1)
    return x1, u


def _cabinet_unit(s, *, name, wire_colour="BU"):
    """A cabinet unit nesting one board once, its boundary connector declared unused."""
    u = s.unit("baseline-cabinet", revision=1, interface="1")
    u.revision(1, date="2026-09-26", text="First release", created="OJB")
    c = u.location(name, "Cabinet")
    grp = u.group("FLD", "Field wiring")
    u.item("DEMO-CONN-2P", designation="P1", at=c, group=grp)
    board_x1, board_scope = _board_unit(u.scope("brd", at=c), wire_colour=wire_colour)
    u.unused(board_x1)
    return u, board_scope


@pytest.fixture(scope="module")
def released(tmp_path_factory):
    """One build, released once per unit: the board, then the cabinet."""
    parts = fr.parts("demo_parts")
    design = Design(parts)
    cabinet_scope, board_scope = _cabinet_unit(design.scope("cab"), name="C1")

    covers = tmp_path_factory.mktemp("covers")
    board_cover = covers / "board.md"
    board_cover.write_text("# Board\n", encoding="utf-8")
    cabinet_cover = covers / "cabinet.md"
    cabinet_cover.write_text("# Cabinet\n", encoding="utf-8")
    board_doc = fr.document("board_scope", board_scope, pages=CABINET_PAGES, cover=board_cover)
    cabinet_doc = fr.document("cabinet_scope", cabinet_scope, pages=CABINET_PAGES, cover=cabinet_cover)

    result = built(parts, design.draft(), board_doc, cabinet_doc)
    _assert_no_errors(result)

    into = tmp_path_factory.mktemp("releases")
    board_target = fr.release(result, into, unit=board_scope)
    cabinet_target = fr.release(result, into, unit=cabinet_scope)
    return result, into, board_target, cabinet_target, board_scope, cabinet_scope


def _baseline_paths(target):
    baseline_dir = target / "baseline"
    return (
        baseline_dir / "listing.json",
        baseline_dir / "manifest.json",
    )


def _copy_into(tmp_path_factory, base_into):
    """A fresh copy of an already-released `into` tree, for a perturbed twin's own release."""
    into = tmp_path_factory.mktemp("into_copy")
    shutil.copytree(base_into, into, dirs_exist_ok=True)
    return into


def test_release_refuses_a_unit_of_the_wrong_type_and_writes_nothing(released, tmp_path_factory):
    """`fr.release`'s `unit=` resolution (`_resolve_unit`, shared with `write`): a value that
    is not `None`, a `Scope` with a unit, a unit `Id`, or a unit release name raises
    `TypeError` before any check or write runs, and `into` stays empty."""
    result, _into, _bt, _ct, _bs, _cs = released
    into = tmp_path_factory.mktemp("bad_unit_type")
    with pytest.raises(TypeError, match="unit="):
        fr.release(result, into, unit=42)
    assert list(into.iterdir()) == []


def test_release_writes_the_document_set_and_the_baseline_files_without_a_model(released):
    _result, _into, board_target, cabinet_target, _board_scope, _cabinet_scope = released
    for target in (board_target, cabinet_target):
        listing_path, manifest_path = _baseline_paths(target)
        assert listing_path.exists()
        assert not (target / "baseline" / "model.json").exists()
        assert manifest_path.exists()
        assert list(target.glob("*.pdf")), f"{target} has no PDF"


def test_release_manifest_has_the_l3_shape(released):
    _result, _into, board_target, _cabinet_target, _board_scope, _cabinet_scope = released
    manifest = json.loads((board_target / "baseline" / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest) == {
        "listing_digest",
        "model_digest",
        "unit",
        "history",
        "packages",
        "part_libraries",
        "tool_versions",
        "warnings",
        "nested",
        "files",
    }
    assert manifest["unit"] == {
        "name": "baseline-board",
        "version": 1,
        "revision": 1,
        "interface": "1",
    }
    assert manifest["history"] == {
        "date": "2026-09-26",
        "text": "Revision 1",
        "created": "OJB",
        "checked": "",
        "approved": "",
    }
    root = tomllib.loads((Path(__file__).parent.parent / "pyproject.toml").read_text())
    members = root["tool"]["uv"]["workspace"]["members"]
    assert {p["name"] for p in manifest["packages"]} == {m[9:] for m in members if m.startswith("packages/")}
    assert {"name": "demo-parts", "version": "0.1.0"} in manifest["part_libraries"]
    assert set(manifest["tool_versions"]) == {"typst"}
    assert manifest["nested"] == []
    assert manifest["files"], "the board's own document set is listed"
    assert all({"path", "sha256"} == set(f) for f in manifest["files"])
    listing_bytes = (board_target / "baseline" / "listing.json").read_bytes()

    assert manifest["listing_digest"] == hashlib.sha256(listing_bytes).hexdigest()


def test_the_cabinets_manifest_names_the_nested_board_release(released):
    _result, _into, _board_target, cabinet_target, _board_scope, _cabinet_scope = released
    manifest = json.loads((cabinet_target / "baseline" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["unit"]["name"] == "baseline-cabinet"
    assert [n["name"] for n in manifest["nested"]] == ["baseline-board"]


def test_release_again_unchanged_writes_nothing(released):
    result, into, board_target, cabinet_target, board_scope, cabinet_scope = released
    mtimes_before = {path: path.stat().st_mtime_ns for target in (board_target, cabinet_target) for path in target.rglob("*") if path.is_file()}
    assert mtimes_before, "the fixture's own releases wrote at least one file"

    returned_board = fr.release(result, into, unit=board_scope)
    returned_cabinet = fr.release(result, into, unit=cabinet_scope)
    assert returned_board == board_target
    assert returned_cabinet == cabinet_target

    mtimes_after = {path: path.stat().st_mtime_ns for target in (board_target, cabinet_target) for path in target.rglob("*") if path.is_file()}
    assert mtimes_before == mtimes_after

    for target in (board_target, cabinet_target):
        stray = [p.name for p in target.parent.iterdir() if p.name.startswith(".release-")]
        assert stray == [], f"the no-op path must never call mkdtemp under {target.parent}"


def test_two_releases_of_the_same_model_give_byte_equal_trees(released, tmp_path_factory):
    result, _into, _board_target, _cabinet_target, board_scope, cabinet_scope = released
    into_a = tmp_path_factory.mktemp("into_a")
    into_b = tmp_path_factory.mktemp("into_b")
    fr.release(result, into_a, unit=board_scope)
    fr.release(result, into_a, unit=cabinet_scope)
    fr.release(result, into_b, unit=board_scope)
    fr.release(result, into_b, unit=cabinet_scope)

    relative_a = sorted(path.relative_to(into_a) for path in into_a.rglob("*") if path.is_file())
    relative_b = sorted(path.relative_to(into_b) for path in into_b.rglob("*") if path.is_file())
    assert relative_a, "the fixture's own build writes at least one file"
    assert relative_a == relative_b
    for rel in relative_a:
        assert (into_a / rel).read_bytes() == (into_b / rel).read_bytes()


def test_release_atomicity_leaves_no_target_and_no_temp_dir_on_a_rename_failure(released, tmp_path_factory, monkeypatch):
    """Can-fail (atomicity): every export and baseline file is written into the temporary
    directory for real; only the final atomic `Path.rename` is made to fail (monkeypatched),
    so this exercises `release`'s own `try`/`finally`/`shutil.rmtree` cleanup directly --
    unlike a probe that raises before `tempfile.mkdtemp` ever runs, which would pass
    """
    result, _into, _board_target, _cabinet_target, board_scope, _cabinet_scope = released
    into = tmp_path_factory.mktemp("fresh")

    def _boom(_self, *_args, **_kwargs):
        msg = "can-fail probe: forced rename failure"
        raise RuntimeError(msg)

    monkeypatch.setattr(Path, "rename", _boom)
    with pytest.raises(RuntimeError, match="can-fail probe"):
        fr.release(result, into, unit=board_scope)

    parent = into / "baseline-board"
    target = parent / "1.1"
    assert not target.exists(), "the real target must not exist"
    stray = [p.name for p in parent.iterdir() if p.name.startswith(".release-")]
    assert stray == [], "no stray temporary directory either"


# -- L4: REVISION_ALREADY_RELEASED for the system release (unit=None) ------------------------
# Amended 2026-09-27: applies to the system exactly as to a unit (a released revision's
# folder never changes), with no subject to name (`subjects=()`, since there is no unit id).


def _system_result(*, extra_item, approved=""):
    parts = fr.parts("demo_parts")
    design = Design(parts)
    design.project(title="Baseline system", number="P-BASELINE", customer="Demo", revision=1, author="OJB")
    design.revision(1, date="2026-09-26", text="First issue", created="OJB", approved=approved)
    if extra_item:
        loc = design.location("SYS", "System")
        grp = design.group("SYS", "System")
        design.item("DEMO-CONN-2P", designation="A1", at=loc, group=grp)
    result = built(parts, design.draft())
    _assert_no_errors(result)
    return result


def test_releasing_the_system_twice_with_a_changed_listing_gives_revision_already_released(
    tmp_path_factory,
):
    into = tmp_path_factory.mktemp("system_release")
    first = _system_result(extra_item=False)
    target = fr.release(first, into)
    assert target == into / "P-BASELINE" / "1.1"
    mtimes_before = {p: p.stat().st_mtime_ns for p in target.rglob("*") if p.is_file()}
    assert mtimes_before, "the first, clean system release did write files"

    second = _system_result(extra_item=True)
    refused = _refused(lambda: fr.release(second, into))
    codes = {f.code for f in refused}
    assert codes == {"REVISION_ALREADY_RELEASED"}

    mtimes_after = {p: p.stat().st_mtime_ns for p in target.rglob("*") if p.is_file()}
    assert mtimes_before == mtimes_after, "the refused release must write nothing"
    stray = [p.name for p in target.parent.iterdir() if p.name.startswith(".release-")]
    assert stray == [], "no stray temporary directory either"


def test_releasing_the_system_twice_unchanged_is_a_no_op(tmp_path_factory):
    into = tmp_path_factory.mktemp("system_release_clean")
    result = _system_result(extra_item=False)
    target = fr.release(result, into)
    mtimes_before = {p: p.stat().st_mtime_ns for p in target.rglob("*") if p.is_file()}
    assert mtimes_before

    again = fr.release(result, into)
    assert again == target
    mtimes_after = {p: p.stat().st_mtime_ns for p in target.rglob("*") if p.is_file()}
    assert mtimes_before == mtimes_after


def test_a_signature_added_to_a_released_revision_is_refused_and_a_manifest_without_history_is_not_compared(tmp_path_factory):
    into = tmp_path_factory.mktemp("system_release_signed")
    target = fr.release(_system_result(extra_item=False), into)
    signed = _system_result(extra_item=False, approved="CD")
    (refused,) = _refused(lambda: fr.release(signed, into))
    assert refused.code == "REVISION_ALREADY_RELEASED"
    assert "revision entry approved (write the entry as released, or raise the revision)" in refused.message

    manifest = target / "baseline" / "manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    manifest.write_text(json.dumps(data | {"history": None}), encoding="utf-8")
    assert fr.release(signed, into) == target
    assert fr.verify(signed, into) == ()
    manifest.unlink()
    assert {f.code for f in _refused(lambda: fr.release(signed, into))} == {"RELEASE_FILE_MISSING"}


def test_an_unrealised_net_is_an_error_that_blocks_the_release(tmp_path_factory):
    """A declared net whose ports are never wired is a NODE_UNREALISED ERROR: the release raises and writes nothing."""
    parts = fr.parts("demo_parts")
    design = Design(parts)
    design.project(title="Baseline system", number="P-NET-WARN", customer="Demo", revision=1, author="OJB")
    design.revision(1, date="2026-09-26", text="First issue", created="OJB")
    loc = design.location("SYS", "System")
    grp = design.group("SYS", "System")
    p1 = design.item("DEMO-CONN-2P", designation="P1", at=loc, group=grp)
    p2 = design.item("DEMO-CONN-2P", designation="P2", at=loc, group=grp)
    design.node("unreal", p1[1], p2[1])  # never wired: two separate physical nets

    result = built(parts, design.draft())
    # R703.1: NODE_UNREALISED is an ERROR now (deliberately raised from WARNING), so it blocks the release.
    expect_codes(result, "NODE_UNREALISED")
    findings = [f for f in fr.check(result) if f.code == "NODE_UNREALISED"]
    assert [f.severity for f in findings] == [fr.Severity.ERROR], findings

    into = tmp_path_factory.mktemp("net_error")
    refused = _refused(lambda: fr.release(result, into))
    assert {f.code for f in refused} == {"NODE_UNREALISED"}
    assert not any(into.rglob("*")), "the refused release must write nothing"


# -- L4: RELEASE_NESTED_UNRELEASED (cabinet released before its board) ----------------------


def test_releasing_the_cabinet_before_the_board_gives_release_nested_unreleased(released, tmp_path_factory):
    """The clean twin is the fixture's own construction above (board, then cabinet, both
    succeed): not duplicated here.
    """
    result, _into, _board_target, _cabinet_target, _board_scope, cabinet_scope = released
    fresh_into = tmp_path_factory.mktemp("cabinet_first")
    refused = _refused(lambda: fr.release(result, fresh_into, unit=cabinet_scope))
    codes = {f.code for f in refused}
    assert codes == {"RELEASE_NESTED_UNRELEASED"}
    assert not (fresh_into / "baseline-cabinet").exists()


# -- L4: REVISION_ALREADY_RELEASED and BASELINE_DIFFERS (a board wire colour changes) --------


@pytest.fixture(scope="module")
def colour_twin(released, tmp_path_factory):
    """The base cabinet+board, rebuilt with the board's wire colour changed.

    Releasing into a copy of the base `into` exercises `REVISION_ALREADY_RELEASED` (the board
    itself, already released unchanged) and `BASELINE_DIFFERS` (the cabinet's own nested-board
    """
    _result, base_into, _bt, _ct, _bs, _cs = released
    parts = fr.parts("demo_parts")
    design = Design(parts)
    cabinet_scope, board_scope = _cabinet_unit(design.scope("cab"), name="C1", wire_colour="BK")
    result = built(parts, design.draft(), unit_document(cabinet_scope))
    _assert_no_errors(result)

    into = _copy_into(tmp_path_factory, base_into)
    return result, into, board_scope, cabinet_scope


@pytest.mark.parametrize(("which", "code"), [(2, "REVISION_ALREADY_RELEASED"), (3, "BASELINE_DIFFERS")], ids=["board", "cabinet"])
def test_board_wire_colour_change_gives_the_boards_and_cabinets_code(colour_twin, which, code):
    result, into, board_scope, cabinet_scope = colour_twin
    refused = _refused(lambda: fr.release(result, into, unit=(None, None, board_scope, cabinet_scope)[which]))
    assert {f.code for f in refused} == {code}
    (finding,) = refused
    assert "conductors" in finding.message


# -- L4: INTERFACE_NOT_BUMPED and RELEASE_NO_HISTORY (a standalone board's own revisions) ----


def _build_interface_board(  # noqa: PLR0913 -- one keyword per release/scenario axis
    parts, *, version=1, revision, interface, with_spare, with_history=True, checked=""
):
    """A standalone board (no cabinet), at `version`/`revision`/`interface`, optionally with a
    second, declared-unused boundary connector `X2` (`with_spare`) so a boundary change is
    possible without also changing the port set of `X1`, and optionally with no `Revision`
    history entry at all (`with_history=False`, the `RELEASE_NO_HISTORY` probe).
    """
    design = Design(parts)
    u = design.scope("ifc").unit("baseline-interface-board", version=version, revision=revision, interface=interface)
    if with_history:
        u.revision(revision, date="2026-09-26", text=f"Revision {revision}", created="OJB", checked=checked)
    grp = u.group("BRD", "I/O board")
    board = u.item("DEMO-PCB-IO", name="board", group=grp)
    x1 = u.item("DEMO-CONN-2P", designation="X1", parent=board, group=grp)
    k1 = u.item("DEMO-RLY-2CO-24", name="k1", parent=board, group=grp)
    wire = u.wiring(colour="BU", cross_section="0.5")
    wire(x1[1], k1.fn("coil").A1)
    wire(x1[2], k1.fn("coil").A2)
    u.boundary(x1)
    if with_spare:
        x2 = u.item("DEMO-CONN-2P", designation="X2", parent=board, group=grp)
        u.boundary(x2)
        u.unused(x2)
    result = built(parts, design.draft(), unit_document(u))
    return result, u


@pytest.fixture(scope="module")
def interface_scenario(tmp_path_factory):
    """A standalone board, released once at revision 1 (`1.1`) with no second connector."""
    parts = fr.parts("demo_parts")
    base_result, base_scope = _build_interface_board(parts, revision=1, interface="1", with_spare=False)
    _assert_no_errors(base_result)
    into = tmp_path_factory.mktemp("interface_base")
    fr.release(base_result, into, unit=base_scope)
    return parts, into


def test_verify_reports_a_revision_entry_changed_after_the_release(interface_scenario):
    """Breaks if `verify` reads the listing only and is silent about an entry `release` refuses."""
    parts, into = interface_scenario
    signed, _ = _build_interface_board(parts, revision=1, interface="1", with_spare=False, checked="AB")
    (found,) = fr.verify(signed, into)
    assert (found.code, found.severity, len(found.subjects)) == ("BASELINE_DIFFERS", fr.Severity.ERROR, 1)
    assert "revision entry checked" in found.message
    assert "cut a new revision with fr.release" in found.message


def test_bumping_the_board_without_bumping_interface_gives_interface_not_bumped(interface_scenario, tmp_path_factory):
    parts, base_into = interface_scenario
    into = _copy_into(tmp_path_factory, base_into)
    result, scope = _build_interface_board(parts, revision=4, interface="1", with_spare=True)
    _assert_no_errors(result)
    refused = _refused(lambda: fr.release(result, into, unit=scope))
    codes = {f.code for f in refused}
    assert codes == {"INTERFACE_NOT_BUMPED"}
    (finding,) = refused
    assert "1.1" in finding.message


def test_bumping_the_board_and_its_interface_releases_cleanly(interface_scenario, tmp_path_factory):
    parts, base_into = interface_scenario
    into = _copy_into(tmp_path_factory, base_into)
    result, scope = _build_interface_board(parts, revision=4, interface="3", with_spare=True)
    target = _release_clean(result, into, scope)
    assert target.exists()
    assert (target / "baseline" / "listing.json").exists()


def test_a_renamed_sibling_folder_is_invisible_to_the_previous_release_lookup(interface_scenario, tmp_path_factory):
    """`_previous_release_listing`'s revision-dir regex guard: a sibling folder that does not
    match `<version>.<revision>` -- here the base release's own `1.1` folder, renamed to look
    like a stray `.release-*` leftover -- is invisible to the lookup, never read as "the
    previous release". Without the guard the release below would instead find the renamed
    """
    parts, base_into = interface_scenario
    into = _copy_into(tmp_path_factory, base_into)
    (into / "baseline-interface-board" / "1.1").rename(into / "baseline-interface-board" / ".release-stale")
    result, scope = _build_interface_board(parts, revision=4, interface="1", with_spare=True)
    target = _release_clean(result, into, scope)
    assert target.exists()


def test_an_empty_sibling_folder_is_skipped_not_read_by_the_previous_release_lookup(
    tmp_path_factory,
):
    """`_previous_release_listing`'s "no stored listing" guard: a sibling revision folder
    that exists (matches the regex) but holds no `baseline/listing.json` yet -- a
    half-finished or hand-placed folder -- is skipped rather than read, so the lookup neither
    crashes nor mistakes it for a real previous release.
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("empty_sibling")
    (into / "baseline-interface-board" / "1.0").mkdir(parents=True)
    result, scope = _build_interface_board(parts, revision=1, interface="1", with_spare=False)
    target = _release_clean(result, into, scope)
    assert target == into / "baseline-interface-board" / "1.1"


def test_removing_the_boards_revision_entry_gives_release_no_history(interface_scenario, tmp_path_factory):
    """`check()` itself already reports `REVISION_CURRENT_MISSING` for a
    revision with no history entry, an `ERROR` unrelated to this test's own L4 subject; the
    can-fail probe here is `RELEASE_NO_HISTORY`'s own presence in the raised set, not the
    whole code set (`check`'s own gap is a separate, already-existing finding).
    """
    parts, base_into = interface_scenario
    into = _copy_into(tmp_path_factory, base_into)
    result, scope = _build_interface_board(parts, revision=4, interface="3", with_spare=True, with_history=False)
    expect_codes(result, "REVISION_CURRENT_MISSING")
    refused = _refused(lambda: fr.release(result, into, unit=scope))
    codes = {f.code for f in refused}
    assert "RELEASE_NO_HISTORY" in codes


# -- L4: INTERFACE_NOT_BUMPED compares only against the PREVIOUS release (order appendix -----
# ruling 2: `derive.release_order`'s "highest (version, revision) pair below", never a scan of
# every on-disk sibling) ----------------------------------------------------------------------


def test_a_lower_version_released_after_a_higher_one_is_not_compared_against_it(
    tmp_path_factory,
):
    """Versions run in parallel: releasing `2.1` first, then `1.1` of the same unit,
    with the same interface and a genuinely different boundary, must NOT raise
    `INTERFACE_NOT_BUMPED` -- `2.1` sorts ABOVE `1.1` (`release_order((2, 1)) > release_order((1,
    1))`), so it is never "the previous release below" `1.1`, and `1.1` has no other sibling
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("previous_release_only")

    higher_result, higher_scope = _build_interface_board(parts, version=2, revision=1, interface="1", with_spare=False)
    higher_target = _release_clean(higher_result, into, higher_scope)

    lower_result, lower_scope = _build_interface_board(parts, version=1, revision=1, interface="1", with_spare=True)
    lower_target = _release_clean(lower_result, into, lower_scope)

    assert higher_target.exists()
    assert lower_target.exists()
    assert higher_target != lower_target


# -- L4: INTERFACE_NOT_BUMPED reads a boundary rating too (owner ruling 3, 2026-09-26) -------


def _build_rating_board(parts, *, revision, wire_colour="BU"):
    """A standalone board at `revision` with `X1` on its boundary."""
    design = Design(parts)
    u = design.scope("rtg").unit("baseline-rating-board", revision=revision, interface="1")
    u.revision(revision, date="2026-09-26", text=f"Revision {revision}", created="OJB")
    grp = u.group("BRD", "I/O board")
    board = u.item("DEMO-PCB-IO", name="board", group=grp)
    x1 = u.item("DEMO-CONN-2P", designation="X1", parent=board, group=grp)
    k1 = u.item("DEMO-RLY-2CO-24", name="k1", parent=board, group=grp)
    wire = u.wiring(colour=wire_colour, cross_section="0.5")
    wire(x1[1], k1.fn("coil").A1)
    wire(x1[2], k1.fn("coil").A2)
    u.boundary(x1)
    result = built(parts, design.draft(), unit_document(u))
    return result, u


@pytest.fixture(scope="module")
def rating_scenario(tmp_path_factory):
    """A standalone board, released once at revision 1 with no boundary rating stated."""
    parts = fr.parts("demo_parts")
    base_result, base_scope = _build_rating_board(parts, revision=1)
    _assert_no_errors(base_result)
    into = tmp_path_factory.mktemp("rating_base")
    fr.release(base_result, into, unit=base_scope)
    return parts, into


def test_a_new_revision_with_the_same_boundary_releases_cleanly(rating_scenario, tmp_path_factory):
    """The clean twin: an internal-only change (wire colour), same boundary, same interface,
    never trips `INTERFACE_NOT_BUMPED` -- the discriminating half of the probe below.
    """
    parts, base_into = rating_scenario
    into = _copy_into(tmp_path_factory, base_into)
    result, scope = _build_rating_board(parts, revision=2, wire_colour="BK")
    target = _release_clean(result, into, scope)
    assert target.exists()


# -- L4: BASELINE_DIFFERS names the board two levels down, not the module in between ---------


def _module_unit(s, *, wire_colour="BU"):
    """A module unit with one own item (a carrier), nesting the board one level deeper.

    `_nested_unit_rows`'s own `min(...)` over `unit_own_roots` needs at least one item of the
    module's own to name an instance, so the module owns a small part-less carrier item
    """
    u = s.unit("baseline-module", revision=1, interface="1")
    u.revision(1, date="2026-09-26", text="First release", created="OJB")
    grp = u.group("MOD", "Module")
    u.item(None, designation="A2", group=grp)
    board_x1, board_scope = _board_unit(u.scope("brd"), wire_colour=wire_colour)
    u.boundary(board_x1)
    return u, board_x1, board_scope


@pytest.fixture(scope="module")
def two_level_scenario(tmp_path_factory):
    """Board nested in a module nested in a cabinet (a two-level case of its own).

    Releasing the cabinet after an inner board change gives `BASELINE_DIFFERS` naming the
    board itself, though the module's own listing (which names the board only by name,
    """
    parts = fr.parts("demo_parts")

    def _build(*, wire_colour):
        design = Design(parts)
        cab = design.scope("deep").unit("baseline-deep-cabinet", revision=1, interface="1")
        cab.revision(1, date="2026-09-26", text="First release", created="OJB")
        c = cab.location("C1", "Cabinet")
        grp = cab.group("FLD", "Field wiring")
        cab.item("DEMO-CONN-2P", designation="P1", at=c, group=grp)
        module_scope, board_x1, board_scope = _module_unit(cab.scope("mod", at=c), wire_colour=wire_colour)
        cab.unused(board_x1)
        result = built(parts, design.draft(), unit_document(cab))
        _assert_no_errors(result)
        return result, board_scope, module_scope, cab

    clean_result, clean_board_scope, clean_module_scope, clean_cabinet_scope = _build(wire_colour="BU")
    into = tmp_path_factory.mktemp("deep_releases")
    fr.release(clean_result, into, unit=clean_board_scope)
    fr.release(clean_result, into, unit=clean_module_scope)
    fr.release(clean_result, into, unit=clean_cabinet_scope)

    perturbed_result, perturbed_board_scope, _perturbed_module_scope, perturbed_cabinet_scope = _build(wire_colour="BK")
    return into, perturbed_board_scope, perturbed_cabinet_scope, perturbed_result


def test_a_deep_board_change_gives_baseline_differs_for_the_board_not_the_module(
    two_level_scenario,
):
    into, perturbed_board_scope, perturbed_cabinet_scope, perturbed_result = two_level_scenario
    refused = _refused(lambda: fr.release(perturbed_result, into, unit=perturbed_cabinet_scope))
    findings = refused
    codes = {f.code for f in findings}
    assert codes == {"BASELINE_DIFFERS"}
    (finding,) = findings
    assert finding.subjects == (perturbed_board_scope.unit_id,)


# -- DESIGNATION_MOVED ----------------------------
# `_pin_source` (_release_checks.py) and `derive.numbering_moves`'s pure
# joins over two `NumberingPins`. No document is authored in any of these fixtures (`release`
# needs none): the point is the numbering pins alone.


def _relay_board(parts, *, revision, coil_b, aux, releases=None):
    """A standalone unit with free-numbered relays (spec's own worked example): `coil-a`
    always present; `coil-b`/`aux` each present only when asked. All three share one class
    code (`K`, `DEMO-RLY-2CO-24`), so free numbering counts them together in `(key, id)` order
    -- `aux` sorts before `coil-a` sorts before `coil-b`. `releases`, when given, is passed
    """
    design = Design(parts)
    u = design.scope("rb").unit("relay-board", revision=revision, interface="1")
    u.revision(revision, date="2026-09-26", text=f"Revision {revision}", created="OJB")
    if aux:
        u.item("DEMO-RLY-2CO-24", name="aux")
    u.item("DEMO-RLY-2CO-24", name="coil-a")
    if coil_b:
        u.item("DEMO-RLY-2CO-24", name="coil-b")
    result = built(parts, design.draft(), unit_document(u), releases=releases)
    return result, u


def test_the_worked_examples_free_numbering_moves_coil_a_and_gives_designation_moved(
    tmp_path_factory,
):
    """The fixed-designations spec's own worked example: releasing `relay-board` `1.1` with
    `coil-a`/`coil-b` free-numbers them `coil-a` -> `K1`, `coil-b` -> `K2` (alphabetical `(key,
    id)` order, `passes.numbering.assign`'s own rule). Revision `1.2` drops `coil-b` and adds
    `aux` (whose key sorts first): free numbering now gives `aux` -> `K1`, `coil-a` -> `K2` --
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("relay_worked_example")

    result_v1, u_v1 = _relay_board(parts, revision=1, coil_b=True, aux=False)
    target_v1 = _release_clean(result_v1, into, u_v1)
    numbering_v1 = json.loads((target_v1 / "baseline" / "numbering.json").read_text(encoding="utf-8"))
    by_last_segment_v1 = {row["key"][-1]: row["text"] for row in numbering_v1["items"]}
    assert by_last_segment_v1["coil-a"] == "K1"
    assert by_last_segment_v1["coil-b"] == "K2"

    result_v2, u_v2 = _relay_board(parts, revision=2, coil_b=False, aux=True)
    _assert_no_errors(result_v2)
    refused = _refused(lambda: fr.release(result_v2, into, unit=u_v2))
    codes = {f.code for f in refused}
    assert "DESIGNATION_MOVED" in codes
    (finding,) = [f for f in refused if f.code == "DESIGNATION_MOVED"]
    assert "K1" in finding.message
    assert "K2" in finding.message


def test_two_releases_and_a_standalone_build_give_byte_equal_numbering(released, tmp_path_factory):
    """Two releases of one build, plus a wholly separate build
    of the same design, give byte-equal `baseline/numbering.json` for the board and the
    cabinet -- the same determinism `test_two_releases_of_the_same_model_give_byte_equal_trees`
    already proves for `listing.json`, extended to the new numbering file.
    """
    result, _into, _bt, _ct, board_scope, cabinet_scope = released
    into_a = tmp_path_factory.mktemp("numbering_a")
    into_b = tmp_path_factory.mktemp("numbering_b")
    fr.release(result, into_a, unit=board_scope)
    fr.release(result, into_a, unit=cabinet_scope)
    fr.release(result, into_b, unit=board_scope)
    fr.release(result, into_b, unit=cabinet_scope)

    parts = fr.parts("demo_parts")
    design = Design(parts)
    standalone_cabinet_scope, standalone_board_scope = _cabinet_unit(design.scope("cab"), name="C1")
    standalone_result = built(parts, design.draft(), unit_document(standalone_cabinet_scope))
    _assert_no_errors(standalone_result)
    into_c = tmp_path_factory.mktemp("numbering_c")
    fr.release(standalone_result, into_c, unit=standalone_board_scope)
    fr.release(standalone_result, into_c, unit=standalone_cabinet_scope)

    for name, into_set in (
        ("baseline-board", (into_a, into_b, into_c)),
        ("baseline-cabinet", (into_a, into_b, into_c)),
    ):
        texts = {(into / name / "1.1" / "baseline" / "numbering.json").read_bytes() for into in into_set}
        assert len(texts) == 1, f"{name}'s numbering.json differs across builds"


def _tagged_relay(parts, *, revision, tag):
    """A standalone unit with one relay named `coil`, its own tag authored directly."""
    design = Design(parts)
    u = design.scope("tag").unit("tagged-relay-unit", revision=revision, interface="1")
    u.revision(revision, date="2026-09-26", text=f"Revision {revision}", created="OJB")
    u.item("DEMO-RLY-2CO-24", name="coil", designation=tag)
    result = built(parts, design.draft(), unit_document(u))
    return result, u


def _partless_tagged_item(parts, *, revision, tag):
    """A standalone unit with one part-less, tagged item (`item.part = None`, a structural
    harness stand-in, `_module_unit`'s own `u.item(None, tag=...)` pattern):
    "a board or harness whose own text changes shows on its own pin."
    """
    design = Design(parts)
    u = design.scope("hns").unit("partless-harness-unit", revision=revision, interface="1")
    u.revision(revision, date="2026-09-26", text=f"Revision {revision}", created="OJB")
    u.item(None, name="hns", designation=tag)
    u.item("DEMO-RLY-2CO-24", name="coil")  # a drawn item, so the unit document has a drawing
    result = built(parts, design.draft(), unit_document(u))
    return result, u


@pytest.mark.parametrize(
    ("build", "tag_v1", "tag_v2"),
    [(_tagged_relay, "K1", "K5"), (_partless_tagged_item, "W1", "W5")],
    ids=["authored-tag", "partless-item-tag"],
)
def test_a_changed_authored_tag_between_two_releases_gives_designation_moved(tmp_path_factory, build, tag_v1, tag_v2):
    """Only the AUTHORED tag changes between the two releases (item key and part unchanged); a part-less item's tag counts too
    (`code=None` in its `NumberingItem`): `DESIGNATION_MOVED` fires as for a free-numbered move.
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("tag_change")

    result_v1, u_v1 = build(parts, revision=1, tag=tag_v1)
    _release_clean(result_v1, into, u_v1)

    result_v2, u_v2 = build(parts, revision=2, tag=tag_v2)
    _assert_no_errors(result_v2)
    refused = _refused(lambda: fr.release(result_v2, into, unit=u_v2))
    codes = {f.code for f in refused}
    assert "DESIGNATION_MOVED" in codes


def test_a_retirement_carries_forward_to_the_next_release(tmp_path_factory):
    """The `retired` carry-forward (`gone_or_moved`): once `coil-b`'s own
    designation retires at revision `1.2` (it is dropped from `relay-board`), the NEXT release,
    `1.3`, still lists it in `baseline/numbering.json`'s own `retired` even though nothing
    changes between `1.2` and `1.3` -- `gone_or_moved` must fold the pin source's own `retired`
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("retirement_carry_forward")

    result_v1, u_v1 = _relay_board(parts, revision=1, coil_b=True, aux=False)
    _release_clean(result_v1, into, u_v1)

    result_v2, u_v2 = _relay_board(parts, revision=2, coil_b=False, aux=False)
    _release_clean(result_v2, into, u_v2)

    result_v3, u_v3 = _relay_board(parts, revision=3, coil_b=False, aux=False)
    _release_clean(result_v3, into, u_v3)

    numbering_v3 = json.loads((into / "relay-board" / "1.3" / "baseline" / "numbering.json").read_text(encoding="utf-8"))
    retired_texts = {entry["text"] for entry in numbering_v3["retired"]}
    assert "K2" in retired_texts, "coil-b's own retired text must carry forward to 1.3"


def _board_with_nested_relay(parts, *, revision, board_tag):
    """A board with a STABLE key (its own `name=`) but an authored tag that changes, nesting
    one relay whose own tag never changes and whose key does not move (same `scope`).
    """
    design = Design(parts)
    u = design.scope("nb").unit("nested-board-unit", revision=revision, interface="1")
    u.revision(revision, date="2026-09-26", text=f"Revision {revision}", created="OJB")
    board = u.item("DEMO-PCB-IO", name="board", designation=board_tag)
    u.item("DEMO-RLY-2CO-24", designation="K1", parent=board)
    result = built(parts, design.draft(), unit_document(u))
    return result, u


def test_a_changed_ancestor_label_gives_designation_moved_only_for_the_ancestor(
    tmp_path_factory,
):
    """The comparison is the item's OWN label (`NumberingItem.text`), never the full
    `item_designation` chain: renaming the enclosing board's own tag between two releases (a
    real move for the BOARD's own pin) while the nested relay's own tag stays `K1` must give
    exactly one `DESIGNATION_MOVED`, for the board alone -- the relay's own printed text never
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("ancestor_label_change")

    result_v1, u_v1 = _board_with_nested_relay(parts, revision=1, board_tag="B1")
    _release_clean(result_v1, into, u_v1)

    result_v2, u_v2 = _board_with_nested_relay(parts, revision=2, board_tag="B2")
    _assert_no_errors(result_v2)
    refused = _refused(lambda: fr.release(result_v2, into, unit=u_v2))
    moved = [f for f in refused if f.code == "DESIGNATION_MOVED"]
    assert len(moved) == 1, "only the board's own pin moved, never the relay's"
    (finding,) = moved
    assert "B1" in finding.message
    assert "B2" in finding.message


def _mixed_partless_and_coded(parts, *, revision, keep_both):
    """A unit with a part-less tagged item (`code=None`) AND a class-coded one, either or both
    retired depending on `keep_both` -- proves `gone_or_moved`'s carry-forward sort tolerates
    a `NumberingRetired.code` of `None` alongside a real class code in the SAME list (a `str`
    vs `None` comparison, caught only by mixing the two in one release, review-caught: no
    """
    design = Design(parts)
    u = design.scope("mix").unit("mixed-partless-unit", revision=revision, interface="1")
    u.revision(revision, date="2026-09-26", text=f"Revision {revision}", created="OJB")
    if keep_both:
        u.item(None, name="hns", designation="W1")
        u.item("DEMO-RLY-2CO-24", name="coil", designation="K1")
    else:
        u.item("DEMO-RLY-2CO-24", name="only-survivor", designation="K9")
    result = built(parts, design.draft(), unit_document(u))
    return result, u


def test_retiring_a_part_less_and_a_coded_item_together_does_not_crash_the_sort(
    tmp_path_factory,
):
    """CAN-FAIL: before `gone_or_moved`'s sort key guarded `code is None`
    the same way it guards `scope is None`, this raised `TypeError` (`'<' not supported
    between instances of 'str' and 'NoneType'`) the moment one release's `retired` list held
    both a part-less entry (`code=None`) and a coded one (`code="K"`) -- exactly this scenario.
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("mixed_partless_retirement")

    result_v1, u_v1 = _mixed_partless_and_coded(parts, revision=1, keep_both=True)
    _release_clean(result_v1, into, u_v1)

    result_v2, u_v2 = _mixed_partless_and_coded(parts, revision=2, keep_both=False)
    _assert_no_errors(result_v2)
    # Both `hns` and `coil` are simply gone (not moved) in v2: no `DESIGNATION_MOVED`, and this
    # call must not raise `TypeError` either -- the point of this test. `gone_or_moved` runs
    # inside `release()` itself (writing `baseline/numbering.json`), regardless of any L4
    # finding, so a crash there would surface here even with a clean release.
    target_v2 = fr.release(result_v2, into, unit=u_v2)

    numbering_v2 = json.loads((target_v2 / "baseline" / "numbering.json").read_text(encoding="utf-8"))
    retired_texts = {entry["text"] for entry in numbering_v2["retired"]}
    assert retired_texts == {"W1", "K1"}


# -- built(releases=) seeding ----------------------


@pytest.mark.rule("WORDS")
@pytest.mark.parametrize(("kept", "fresh"), [pytest.param("K1", "K3", id="RELEASE-PIN-SEEDING")])
def test_the_worked_example_with_releases_keeps_coil_as_number_and_reserves_coil_bs(tmp_path_factory, kept, fresh):
    """With `releases=` at BUILD time, `coil-a` keeps `K1` across the
    revision that drops `coil-b` and adds `aux`, and `aux` gets `K3` (not `K2`, `coil-b`'s
    retired number) -- both the no-reuse rule and the seeding, together. The v1.2 release
    succeeds with no `DESIGNATION_MOVED` (the seeding is exactly what makes that true; compare
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("relay_worked_example_seeded")

    result_v1, u_v1 = _relay_board(parts, revision=1, coil_b=True, aux=False)
    _release_clean(result_v1, into, u_v1)

    result_v2, u_v2 = _relay_board(parts, revision=2, coil_b=False, aux=True, releases=into)
    _assert_no_errors(result_v2)
    pins_v2 = numbering_pins.pins(result_v2.model, u_v2.unit_id)
    by_last_segment = {row.key[-1]: row.text for row in pins_v2.items}
    assert by_last_segment["coil-a"] == kept, "coil-a's pinned number must survive the reshuffle"
    assert by_last_segment["aux"] == fresh, "aux must skip both K1 (pinned) and K2 (reserved)"

    target_v2 = fr.release(result_v2, into, unit=u_v2)
    assert target_v2.exists()


def _movable_relay(parts, *, revision, under_board2):
    """A unit with two boards and one relay of a stable key, nested under whichever board
    `under_board2` names -- the relay's identity (`unit_relative_
    key`) never changes, only its designating ancestor.
    """
    design = Design(parts)
    u = design.scope("mv").unit("movable-unit", revision=revision, interface="1")
    u.revision(revision, date="2026-09-26", text=f"Revision {revision}", created="OJB")
    board1 = u.item("DEMO-PCB-IO", name="board1")
    board2 = u.item("DEMO-PCB-IO", name="board2")
    u.item("DEMO-RLY-2CO-24", name="relay", parent=board2 if under_board2 else board1)
    result = built(parts, design.draft(), unit_document(u))
    return result, u


def test_an_item_moved_to_another_board_takes_a_new_number_and_reserves_the_old_one(
    tmp_path_factory,
):
    """`relay` moves from `board1` to `board2` between two revisions. Free
    numbering alone would give it `K1` in board2's group regardless (board2 has no other
    class-K item), so the real proof is in the pin file: `board1`'s old pin (`K1`, `scope`
    board1's relative key) is RESERVED, not silently dropped, and no `DESIGNATION_MOVED` fires
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("movable_relay")

    result_v1, u_v1 = _movable_relay(parts, revision=1, under_board2=False)
    _release_clean(result_v1, into, u_v1)

    design = Design(parts)
    u_v2 = design.scope("mv").unit("movable-unit", revision=2, interface="1")
    u_v2.revision(2, date="2026-09-26", text="Revision 2", created="OJB")
    board1 = u_v2.item("DEMO-PCB-IO", name="board1")
    board2 = u_v2.item("DEMO-PCB-IO", name="board2")
    u_v2.item("DEMO-RLY-2CO-24", name="relay", parent=board2)
    result_v2 = built(parts, design.draft(), unit_document(u_v2), releases=into)
    _assert_no_errors(result_v2)
    # board1/board2 are top-level items of the unit's own scope: each one's own relative key
    # is simply its own name, one plain segment, with no further ancestor board of its own.
    assert unit_relative_key(result_v2.model, board1.id) == ("board1",)
    assert unit_relative_key(result_v2.model, board2.id) == ("board2",)

    target_v2 = fr.release(result_v2, into, unit=u_v2)
    numbering_v2 = json.loads((target_v2 / "baseline" / "numbering.json").read_text(encoding="utf-8"))
    by_key = {tuple(row["key"]): row for row in numbering_v2["items"]}
    assert by_key[("relay",)]["scope"] == ["board2"], "relay's pin now names its NEW board"
    retired_scopes = {(entry["scope"] and tuple(entry["scope"]), entry["text"]) for entry in numbering_v2["retired"]}
    assert ((("board1",), "K1")) in retired_scopes, "board1's old K1 pin must be reserved"


def test_version_2s_first_release_seeds_no_pins_from_version_1(tmp_path_factory):
    """Version 2 starts again at revision 1, free-numbered -- `same_version`'s
    filter (already proven at the release-order level) means
    `_pin_source` finds nothing for `(name, version=2, revision=1)` even though `1.1` of the
    same name is already released, so seeding never runs and version 2 numbers exactly as an
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("version_seeding")

    result_v1, u_v1 = _relay_board(parts, revision=1, coil_b=True, aux=False)
    _release_clean(result_v1, into, u_v1)

    design = Design(parts)
    u_v2 = design.scope("rb2").unit("relay-board", version=2, revision=1, interface="1")
    u_v2.revision(1, version=2, date="2026-09-26", text="First v2 release", created="OJB")
    u_v2.item("DEMO-RLY-2CO-24", name="aux")
    u_v2.item("DEMO-RLY-2CO-24", name="coil-a")
    result_v2 = built(parts, design.draft(), unit_document(u_v2), releases=into)
    _assert_no_errors(result_v2)
    assert u_v2.unit_id is not None
    pins_v2 = numbering_pins.pins(result_v2.model, u_v2.unit_id)
    by_last_segment = {row.key[-1]: row.text for row in pins_v2.items}
    # Free numbering, (key, id) order: "aux" sorts before "coil-a".
    assert by_last_segment == {"aux": "K1", "coil-a": "K2"}

    target_v2 = fr.release(result_v2, into, unit=u_v2)
    assert target_v2.exists()


def test_an_authored_pin_is_never_auto_seeded_onto_a_now_untagged_item(tmp_path_factory):
    """Acceptance ("seeds only the assigned ones"): `coil`'s tag `K5` in
    `1.1` is an AUTHORED pin (`authored=True` in the stored file) -- deliberately a number free
    numbering would never itself produce for a single-item group, so seeding it would be
    visibly wrong. Revision `1.2` removes the tag; the seeding must skip an authored pin, so
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("authored_guard")

    design_v1 = Design(parts)
    u_v1 = design_v1.scope("ag").unit("authored-guard-unit", revision=1, interface="1")
    u_v1.revision(1, date="2026-09-26", text="Revision 1", created="OJB")
    u_v1.item("DEMO-RLY-2CO-24", name="coil", designation="K5")
    result_v1 = built(parts, design_v1.draft(), unit_document(u_v1))
    _release_clean(result_v1, into, u_v1)

    design_v2 = Design(parts)
    u_v2 = design_v2.scope("ag").unit("authored-guard-unit", revision=2, interface="1")
    u_v2.revision(2, date="2026-09-26", text="Revision 2", created="OJB")
    u_v2.item("DEMO-RLY-2CO-24", name="coil")
    result_v2 = built(parts, design_v2.draft(), unit_document(u_v2), releases=into)
    _assert_no_errors(result_v2)
    assert u_v2.unit_id is not None
    pins_v2 = numbering_pins.pins(result_v2.model, u_v2.unit_id)
    (row,) = pins_v2.items
    assert row.authored is False, "the pass assigned it, the seeding never wrote a tag"
    assert row.text == "K1", "an authored pin (K5) must never be auto-seeded onto a bare item"


def test_seeding_skips_an_item_outside_the_unit_and_one_already_tagged(tmp_path_factory):
    """Coverage: `derive.pin_positions`'s own-unit-only filter, exercised by a top-level
    item that belongs to no unit at all (`item.unit != unit`), and `seed_pins`'s already-tagged
    guard, exercised by a current item that has since become independently tagged (`coil`
    itself, `item_record.tag is not None`) -- neither is seeded, and this build still succeeds.
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("seeding_skips")

    design_v1 = Design(parts)
    u_v1 = design_v1.scope("sk1").unit("seeding-skip-unit", revision=1, interface="1")
    u_v1.revision(1, date="2026-09-26", text="Revision 1", created="OJB")
    u_v1.item("DEMO-RLY-2CO-24", name="coil")
    result_v1 = built(parts, design_v1.draft(), unit_document(u_v1))
    _release_clean(result_v1, into, u_v1)

    design_v2 = Design(parts)
    design_v2.item("DEMO-CONN-2P", designation="P1")  # unit=None: outside every unit, line 310's OR
    u_v2 = design_v2.scope("sk1").unit("seeding-skip-unit", revision=2, interface="1")
    u_v2.revision(2, date="2026-09-26", text="Revision 2", created="OJB")
    u_v2.item("DEMO-RLY-2CO-24", name="coil", designation="K9")  # now independently tagged
    result_v2 = built(parts, design_v2.draft(), unit_document(u_v2), releases=into)
    _assert_no_errors(result_v2)
    assert u_v2.unit_id is not None
    pins_v2 = numbering_pins.pins(result_v2.model, u_v2.unit_id)
    (row,) = pins_v2.items
    assert row.authored is True
    assert row.text == "K9"


def test_pin_source_skips_a_same_version_sibling_ordered_above_the_current_one(
    tmp_path_factory,
):
    """Coverage (`_pin_source`'s own "at or below" filter): with `1.1` and `1.3` released,
    `1.2`'s pin source is `1.1`, never `1.3` -- `1.3` sorts ABOVE `1.2` and must be skipped, not
    merely deprioritised.
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("pin_source_order_skip")

    result_1, u_1 = _relay_board(parts, revision=1, coil_b=True, aux=False)
    _release_clean(result_1, into, u_1)

    design_3 = Design(parts)
    u_3 = design_3.scope("rb").unit("relay-board", revision=3, interface="1")
    u_3.revision(3, date="2026-09-26", text="Revision 3", created="OJB")
    u_3.item("DEMO-RLY-2CO-24", name="coil-a")
    result_3 = built(parts, design_3.draft(), unit_document(u_3))
    _release_clean(result_3, into, u_3)

    result_2, u_2 = _relay_board(parts, revision=2, coil_b=False, aux=True, releases=into)
    _assert_no_errors(result_2)
    assert u_2.unit_id is not None
    pins_2 = numbering_pins.pins(result_2.model, u_2.unit_id)
    by_last_segment = {row.key[-1]: row.text for row in pins_2.items}
    assert by_last_segment["coil-a"] == "K1", "1.1's pin, not 1.3's, must be the source"
    assert by_last_segment["aux"] == "K3", "1.1's coil-b (K2) is still reserved"


def test_pin_source_skips_a_sibling_with_no_stored_numbering_file(tmp_path_factory):
    """Coverage (`_pin_source`): a same-version, in-order sibling whose own `baseline/
    numbering.json` is missing (an old release, from before this feature) is skipped, not
    read as a pin source -- the build then numbers freely, with no crash.
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("pin_source_no_numbering_file")

    result_1, u_1 = _relay_board(parts, revision=1, coil_b=True, aux=False)
    target_1 = _release_clean(result_1, into, u_1)
    (target_1 / "baseline" / "numbering.json").unlink()

    result_2, u_2 = _relay_board(parts, revision=2, coil_b=False, aux=True, releases=into)
    _assert_no_errors(result_2)
    assert u_2.unit_id is not None
    pins_2 = numbering_pins.pins(result_2.model, u_2.unit_id)
    by_last_segment = {row.key[-1]: row.text for row in pins_2.items}
    # Free numbering, (key, id) order: no pin source at all, exactly as if releases= were None.
    assert by_last_segment == {"aux": "K1", "coil-a": "K2"}


# -- fr.diff and release()'s changes.md/.csv ---------------------------


def _second_board_release(parts, into, *, revision, version=1, wire_colour):
    """A fresh standalone build of `baseline-board` at `(version, revision)`, wire recoloured,
    released into `into` (already holding the shared fixture's first release) -- mirrors
    `_build_interface_board`'s own pattern of a complete fresh build per release, never an
    incremental edit of an already-built model.
    """
    design = Design(parts)
    _x1, u = _board_unit(design.scope("brd"), wire_colour=wire_colour, revision=revision, version=version)
    result = built(parts, design.draft(), unit_document(u))
    target = _release_clean(result, into, u)
    return result, u, target


@pytest.fixture(scope="module")
def second_board_scenario(released, tmp_path_factory):
    """The shared fixture's board, re-released once more at `1.2` (wire recoloured BU to RD),
    into its own copy of `into` -- `changes.md`/`.csv` there, plus the diff independently
    computed from the two stored listings, shared by every M3/M4 test below that needs a
    second release already in place.
    """
    _result, base_into, _board_target, _cabinet_target, _board_scope, _cabinet_scope = released
    parts = fr.parts("demo_parts")
    into = _copy_into(tmp_path_factory, base_into)
    second_result, second_unit, second_target = _second_board_release(parts, into, revision=2, wire_colour="RD")
    first_listing = baseline.loads((into / "baseline-board" / "1.1" / "baseline" / "listing.json").read_text(encoding="utf-8"))
    second_listing = baseline.loads((second_target / "baseline" / "listing.json").read_text(encoding="utf-8"))
    expected_diff = baseline.diff(first_listing, second_listing)
    expected_md = changes_markdown(expected_diff)
    expected_csv = changes_csv(expected_diff, model=second_result.model)
    return parts, into, second_target, second_unit, expected_diff, expected_md, expected_csv


def test_the_first_release_writes_neither_changes_file(released):
    """`release`'s code never runs at all on a unit's first release (no
    sibling folder yet, `_previous_release_listing` returns `None`).
    """
    _result, _into, board_target, _cabinet_target, _board_scope, _cabinet_scope = released
    assert not (board_target / "changes.md").exists()
    assert not (board_target / "data" / "changes.csv").exists()


def test_a_second_release_writes_both_change_files_matching_the_independent_diff(
    second_board_scenario,
):
    """`release`'s own `changes.md`/`.csv` are byte-equal to the same diff
    computed independently from the two stored listings, and the Markdown names the actual
    wire colour change -- a content check beyond self-consistency, catching an argument-order
    regression even if this test's own diff call happened to share a bug with `release()`'s.
    """
    _parts, _into, second_target, _unit, expected_diff, expected_md, expected_csv = second_board_scenario
    assert expected_diff.changes, "the wire colour change must produce at least one row"
    assert (second_target / "changes.md").read_text(encoding="utf-8") == expected_md
    assert (second_target / "data" / "changes.csv").read_text(encoding="utf-8") == expected_csv
    assert "colour BU → RD" in expected_md


def test_the_manifest_lists_both_change_files_with_hashes(second_board_scenario):
    """`_manifest`'s `files` entries cover `changes.md`/`.csv` too, each with a
    `sha256` matching the actual bytes on disk.
    """
    _parts, _into, second_target, _unit, _diff, _md, _csv = second_board_scenario
    manifest = json.loads((second_target / "baseline" / "manifest.json").read_text(encoding="utf-8"))
    files_by_path = {entry["path"]: entry for entry in manifest["files"]}
    assert {"changes.md", "data/changes.csv"} <= set(files_by_path)
    for name in ("changes.md", "data/changes.csv"):
        actual_bytes = (second_target / name).read_bytes()
        assert files_by_path[name]["sha256"] == hashlib.sha256(actual_bytes).hexdigest()


def test_sk_diff_before_releasing_matches_the_eventual_changes_md(released, second_board_scenario, tmp_path_factory):
    """`fr.diff`, called on the same second-revision build BEFORE it is ever
    released, against a fresh `into` holding only the first release, gives the same Markdown
    the eventual `release()` call writes to `changes.md`.
    """
    _result, base_into, _board_target, _cabinet_target, _board_scope, _cabinet_scope = released
    _parts, _into, _second_target, _unit, _diff, expected_md, _csv = second_board_scenario
    parts = fr.parts("demo_parts")
    fresh_into = _copy_into(tmp_path_factory, base_into)
    design = Design(parts)
    _x1, u = _board_unit(design.scope("brd"), wire_colour="RD", revision=2)
    result = built(parts, design.draft(), unit_document(u))
    _assert_no_errors(result)

    text = fr.diff(result, fresh_into, unit=u)
    assert text == expected_md


def test_sk_diff_with_no_release_at_all_raises_file_not_found(tmp_path_factory):
    """No `<baselines>/<name>/` directory exists at all -- `fr.diff` raises
    `FileNotFoundError`, naming the directory it looked under.
    """
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("diff_no_release")
    design = Design(parts)
    _x1, u = _board_unit(design.scope("brd"))
    result = built(parts, design.draft(), unit_document(u))
    _assert_no_errors(result)

    with pytest.raises(FileNotFoundError) as exc:
        fr.diff(result, into, unit=u)
    assert "baseline-board" in str(exc.value)


def test_sk_diff_against_the_current_release_shows_only_the_unreleased_edit(
    second_board_scenario,
):
    """With `1.2` already released (wire BU to RD, `second_board_scenario`), one
    more in-memory edit at the SAME revision (wire RD to BK) makes `fr.diff`'s default branch
    read the CURRENT release folder as `a` -- the returned Markdown shows only the new edit,
    never the original `1.1` to `1.2` change.
    """
    parts, into, _second_target, _unit, _diff, _md, _csv = second_board_scenario
    design = Design(parts)
    _x1, u = _board_unit(design.scope("brd"), wire_colour="BK", revision=2)
    result = built(parts, design.draft(), unit_document(u))
    _assert_no_errors(result)

    text = fr.diff(result, into, unit=u)
    assert "colour RD → BK" in text
    assert "colour BU → RD" not in text


def test_sk_diff_against_an_explicit_revision_reads_that_release_directly(
    second_board_scenario,
):
    """M3: `against=` names a specific released `<version>.<revision>` folder, read directly
    (`_stored_listing_text(candidate)`), distinct from the default branch's current-release
    lookup -- the gap an earlier fix left open in `fransys`'s own coverage. With `1.1` (wire
    BU) and `1.2` (wire RD) both released (`second_board_scenario`) and a third, unreleased
    """
    parts, into, _second_target, _unit, _diff, _md, _csv = second_board_scenario
    design = Design(parts)
    _x1, u = _board_unit(design.scope("brd"), wire_colour="BK", revision=3)
    result = built(parts, design.draft(), unit_document(u))
    _assert_no_errors(result)

    default_text = fr.diff(result, into, unit=u)
    against_text = fr.diff(result, into, unit=u, against="1.1")

    assert "colour RD → BK" in default_text
    assert "colour BU → RD" not in default_text

    assert "colour BU → BK" in against_text
    assert "colour RD → BK" not in against_text


def test_a_cross_version_release_gives_a_version_change_row(second_board_scenario):
    """Releasing `2.1` right after `1.2` (same boundary and interface, only the
    release numbers differ) gives a `Change` row naming `version`, and `changes.md` matches
    the independently computed diff from `1.2`.
    """
    parts, into, _second_target, _unit, _diff, _md, _csv = second_board_scenario
    design = Design(parts)
    _x1, u = _board_unit(design.scope("brd"), wire_colour="RD", version=2, revision=1)
    result = built(parts, design.draft(), unit_document(u))
    third_target = _release_clean(result, into, u)

    second_listing = baseline.loads((into / "baseline-board" / "1.2" / "baseline" / "listing.json").read_text(encoding="utf-8"))
    third_listing = baseline.loads((third_target / "baseline" / "listing.json").read_text(encoding="utf-8"))
    expected_diff = baseline.diff(second_listing, third_listing)
    version_changes = [c for c in expected_diff.changes if c.section == "unit" and c.field == "version"]
    assert version_changes, "a version bump must produce a version change row"

    md = (third_target / "changes.md").read_text(encoding="utf-8")
    assert "changes from 1.2 to 2.1" in md
    assert md == changes_markdown(expected_diff)


def test_a_noop_rerelease_leaves_the_change_files_mtimes_unchanged(second_board_scenario):
    """Releasing the exact same model again over an already-released revision
    takes `release`'s early-return no-op path, which never reaches the M4 code at all -- both
    `changes.md` and `.csv` keep their original mtimes.
    """
    parts, into, second_target, _unit, _diff, _md, _csv = second_board_scenario
    md_mtime = (second_target / "changes.md").stat().st_mtime_ns
    csv_mtime = (second_target / "data" / "changes.csv").stat().st_mtime_ns

    design = Design(parts)
    _x1, u = _board_unit(design.scope("brd"), wire_colour="RD", revision=2)
    result = built(parts, design.draft(), unit_document(u))
    returned = _release_clean(result, into, u)
    assert returned == second_target

    assert (second_target / "changes.md").stat().st_mtime_ns == md_mtime
    assert (second_target / "data" / "changes.csv").stat().st_mtime_ns == csv_mtime


# -- L5: fr.verify (decision 0051) -----------------------------------------
# `released` and `colour_twin`, above, are step 3's own module-scope fixtures (root CLAUDE.md's
# speed rule: a test over 1 s shares its build), reused here rather than building a third pair.


def test_verify_after_the_fixtures_own_releases_is_empty(released):
    """Acceptance (L5): with the board and cabinet both released and nothing
    changed since, `verify` reports nothing at all.
    """
    result, into, _board_target, _cabinet_target, _board_scope, _cabinet_scope = released
    assert fr.verify(result, into) == ()


def test_verify_after_the_colour_change_gives_one_baseline_differs_for_the_board(colour_twin):
    """Acceptance: `colour_twin`'s own perturbed build was never re-released -- `verify` alone,
    with no call to `release` at all, still catches the board's own drift: one
    `BASELINE_DIFFERS`, naming the board, never the cabinet (whose own listing only names the
    board by name/version/revision, untouched by its internal wiring -- the same reason
    """
    result, into, board_scope, _cabinet_scope = colour_twin
    findings = fr.verify(result, into)
    assert [f.code for f in findings] == ["BASELINE_DIFFERS"]
    (finding,) = findings
    assert finding.subjects == (board_scope.unit_id,)
    assert "conductors" in finding.message


def test_verify_gives_one_baseline_differs_per_board_instance_not_per_release(
    tmp_path_factory,
):
    """Acceptance ("one `BASELINE_DIFFERS` per board instance"): two
    cabinets, each nesting its own instance of the SAME `baseline-board` release (equal
    content, so they dedupe onto one `UnitRelease`, `_cabinet_unit`'s own two-call pattern), one
    release each (releasing through either instance covers the shared release identity). Both
    """
    parts = fr.parts("demo_parts")
    design = Design(parts)
    cab1_scope, board1_scope = _cabinet_unit(design.scope("cab1"), name="C1")
    cab2_scope, _board2_scope = _cabinet_unit(design.scope("cab2"), name="C2")
    result = built(parts, design.draft(), unit_document(cab1_scope), unit_document(cab2_scope))
    _assert_no_errors(result)

    into = tmp_path_factory.mktemp("two_board_instances")
    fr.release(result, into, unit=board1_scope)
    fr.release(result, into, unit=cab1_scope)

    changed_design = Design(parts)
    changed_cab1_scope, changed_board1_scope = _cabinet_unit(changed_design.scope("cab1"), name="C1", wire_colour="BK")
    changed_cab2_scope, changed_board2_scope = _cabinet_unit(changed_design.scope("cab2"), name="C2", wire_colour="BK")
    changed_result = built(parts, changed_design.draft(), unit_document(changed_cab1_scope), unit_document(changed_cab2_scope))
    changed_errors = [f for f in fr.check(changed_result) if f.severity is fr.Severity.ERROR]
    assert changed_errors == [], changed_errors

    findings = fr.verify(changed_result, into)
    assert [f.code for f in findings] == ["BASELINE_DIFFERS", "BASELINE_DIFFERS"]
    subjects = {finding.subjects for finding in findings}
    assert subjects == {
        (changed_board1_scope.unit_id,),
        (changed_board2_scope.unit_id,),
    }
    assert changed_board1_scope.unit_id != changed_board2_scope.unit_id


def test_verify_gives_nothing_for_a_unit_with_no_stored_baseline(tmp_path_factory):
    """Acceptance: a unit never released at all -- `verify` against an empty baselines root
    reports nothing, the same "no stored baseline, not reported" rule L4's own nested check
    follows (`_nested_release_findings`'s `RELEASE_NESTED_UNRELEASED` branch, which `verify`
    itself never raises: it only ever answers "does it differ", never "was it released").
    """
    parts = fr.parts("demo_parts")
    result, _scope = _build_interface_board(parts, revision=1, interface="1", with_spare=False)
    _assert_no_errors(result)
    empty_into = tmp_path_factory.mktemp("verify_no_baseline")
    assert fr.verify(result, empty_into) == ()


def test_verify_writes_nothing_the_baselines_trees_hashes_and_mtimes_stay_equal(colour_twin):
    """L5: `verify` reads `<baselines>` only, never writes into it -- every file's hash and
    mtime under `into` stays exactly as `released` (this fixture's own base) left it, before and
    after a `verify` call that itself reports a real `BASELINE_DIFFERS` (not a vacuous check
    where nothing was ever read).
    """
    result, into, _board_scope, _cabinet_scope = colour_twin
    before = {path: (path.stat().st_mtime_ns, hashlib.sha256(path.read_bytes()).hexdigest()) for path in into.rglob("*") if path.is_file()}
    assert before, "the fixture's own releases wrote at least one file"

    findings = fr.verify(result, into)
    assert findings, "this test's own point is a real BASELINE_DIFFERS, not a vacuous check"

    after = {path: (path.stat().st_mtime_ns, hashlib.sha256(path.read_bytes()).hexdigest()) for path in into.rglob("*") if path.is_file()}
    assert before == after


def test_verify_checks_the_system_too_when_the_model_has_a_project(tmp_path_factory):
    """Acceptance: `verify` walks the system (`unit=None`) as well as every real unit, but
    only when the model actually holds a `Project` record (`_system_result`, above, is the one
    fixture in this file that calls `design.project(...)` at all) -- a clean system release
    verifies empty, and a second, unreleased build with one extra item gives one
    """
    into = tmp_path_factory.mktemp("verify_system")
    first = _system_result(extra_item=False)
    fr.release(first, into)
    assert fr.verify(first, into) == ()

    second = _system_result(extra_item=True)
    findings = fr.verify(second, into)
    assert [f.code for f in findings] == ["BASELINE_DIFFERS"]
    (finding,) = findings
    assert finding.subjects == ()


def test_verify_skips_the_system_with_no_project_record_at_all(released):
    """Acceptance: `released`'s own fixture build authors no `Project` at all (`_cabinet_unit`/
    `_board_unit` never call `design.project(...)`), so `baseline.listing(model, None)` -- and
    `_release_target(model, None, ...)`'s own `project.number` -- has nothing to read; `verify`
    must skip the system entirely rather than raise, which is exactly why this fixture's own
    """
    result, into, _board_target, _cabinet_target, _board_scope, _cabinet_scope = released

    assert not projects(result.model), "this fixture's own point: no Project record exists"
    assert fr.verify(result, into) == ()


# -- model-0212, point REMOVED-PARENT: parent is never compared against a stored listing ----


def test_an_old_listing_without_parent_matches_the_new_derived_one(released, tmp_path_factory):
    """A listing stored before `parent` existed matches the fresh one: no `BASELINE_DIFFERS`,
    no `REVISION_ALREADY_RELEASED`, until it is released again.
    """
    result, base_into, board_target, _cabinet_target, board_scope, _cabinet_scope = released
    into = _copy_into(tmp_path_factory, base_into)
    stripped = 0
    for path in into.rglob("listing.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        for row in data["items"]:
            stripped += row.pop("parent", None) is not None
        path.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    assert stripped, "the fixture holds parented items, or this test proves nothing"

    codes = {f.code for f in fr.verify(result, into)}
    assert "BASELINE_DIFFERS" not in codes
    target = fr.release(result, into, unit=board_scope)
    assert target == into / board_target.relative_to(base_into)


def test_a_listing_6_revision_cut_by_0_22_4_verifies_with_a_note_and_releases_the_next(tmp_path, monkeypatch):
    """BASELINE-V6 (designer R1807): listing 6 and 7 are one rule set, so a revision cut by 0.22.4 reads,
    `fr.verify` only notes that it lists no facts (R7496), and `fr.release` cuts revision 2 with a `changes.md`.
    """
    from stale_releases import cut_old, unit_id

    from fransys_model.derive import baseline_codec

    parts = fr.parts("demo_parts")
    design = Design(parts)
    _x1, u = _board_unit(design.scope("brd"))
    first = built(parts, design.draft(), unit_document(u))
    folder = _release_clean(first, tmp_path, u)
    with monkeypatch.context() as patch:
        patch.setattr(baseline_codec, "KEYED_LISTING_VERSION", 6)
        cut_old(folder, first, "baseline-board", "0.22.4", baseline.listing(first.model, unit_id(first, "baseline-board")))
    assert '"listing_version":6' in (folder / "baseline" / "listing.json").read_text(encoding="utf-8")
    assert [f.code for f in fr.verify(first, tmp_path)] == ["BASELINE_RULES_MOVED_NOTE"]
    _result, _unit, second = _second_board_release(parts, tmp_path, revision=2, wire_colour="RD")
    assert "colour BU → RD" in (second / "changes.md").read_text(encoding="utf-8")


def test_a_container_over_a_listing_6_nested_revision_is_refused_until_it_is_rebaselined(released, tmp_path_factory, monkeypatch):
    """BASELINE-V6 (designer R1807): `fr.release` of a container reads the nested unit's stored revisions
    (`_pin_source` -> `read_stored` -> `baseline.loads`); one cut by 0.22.4 at listing 6 reads, and lists no
    facts, so the parent release is refused until one `fr.rebaseline` (R7496 addition 1).
    """
    import shutil

    from stale_releases import cut_old, unit_id

    from fransys_model.derive import baseline_codec

    result, base_into, _board_target, _cabinet_target, _board_scope, cabinet_scope = released
    into = _copy_into(tmp_path_factory, base_into)
    shutil.rmtree(into / "baseline-cabinet")
    board_folder = next((into / "baseline-board").iterdir())
    with monkeypatch.context() as patch:
        patch.setattr(baseline_codec, "KEYED_LISTING_VERSION", 6)
        cut_old(board_folder, result, "baseline-board", "0.22.4", baseline.listing(result.model, unit_id(result, "baseline-board")))
    assert '"listing_version":6' in (board_folder / "baseline" / "listing.json").read_text(encoding="utf-8")
    (refused,) = _refused(lambda: fr.release(result, into, unit=cabinet_scope))
    assert refused.code == "BASELINE_RULES_MOVED_REFUSED"
    assert "so they and the nested units' designations were not compared" in refused.message
    assert "content is unchanged" not in refused.message
    fr.rebaseline(result, into, unit="baseline-board")
    cabinet = fr.release(result, into, unit=cabinet_scope)
    assert (cabinet / "baseline" / "manifest.json").exists()
    assert fr.verify(result, into) == ()


def test_a_renamed_old_hyphen_label_stays_retired_as_released(tmp_path_factory):
    """R6863: "ABC-01" was a legal label when released, so the release is written with "ABC2" and edited."""
    parts = fr.parts("demo_parts")
    into = tmp_path_factory.mktemp("old_label")

    def board(revision, tag, releases=None):
        design = Design(parts)
        u = design.scope("old").unit("old-label-unit", revision=revision, interface="1")
        u.revision(revision, date="2026-09-26", text=f"Revision {revision}", created="OJB")
        u.item("DEMO-RLY-2CO-24", designation=tag)
        return built(parts, design.draft(), unit_document(u), releases=releases), u

    first, u_1 = board(1, "ABC2")
    pins = _release_clean(first, into, u_1) / "baseline" / "numbering.json"
    pins.write_text(pins.read_text(encoding="utf-8").replace("ABC2", "ABC-01"), encoding="utf-8")

    result, u = board(2, "ABC1", releases=into)
    target = _release_clean(result, into, u)

    retired = json.loads((target / "baseline" / "numbering.json").read_text(encoding="utf-8"))["retired"]
    assert [entry["text"] for entry in retired] == ["ABC-01"]
