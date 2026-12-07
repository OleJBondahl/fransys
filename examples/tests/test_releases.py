"""The committed `releases/` folders still match the model (`fr.verify`).

A released revision is frozen: if the design changes, the unit's revision is raised and released
again, never edited in place. The twin test shows the check can fail.
"""

from pathlib import Path

import fransys as fr

RELEASES = Path(__file__).resolve().parent.parent / "pump-station" / "releases"


def test_the_cabinet_is_released() -> None:
    assert (RELEASES / "pump-cabinet" / "1.13" / "baseline" / "listing.json").is_file()


def test_verify_finds_no_difference_from_the_releases(built: tuple) -> None:
    result, _out_dir, _intermediates = built
    assert fr.verify(result, RELEASES) == ()


def test_verify_fails_when_a_released_listing_changes(built: tuple, tmp_path: Path) -> None:
    """Can-fail proof: the same check reports a finding against an edited copy of a release."""
    result, _out_dir, _intermediates = built
    copy = tmp_path / "releases"
    for source in RELEASES.rglob("*"):
        if source.is_file():
            target = copy / source.relative_to(RELEASES)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
    listing = copy / "pump-cabinet" / "1.13" / "baseline" / "listing.json"
    text = listing.read_text(encoding="utf-8")
    assert "LC1D09BD" in text
    listing.write_text(text.replace("LC1D09BD", "LC1D09BX", 1), encoding="utf-8")
    assert fr.verify(result, copy)


def test_injection_box_release_matches_the_model(load_build) -> None:
    """The injection example's frozen release still verifies against a fresh build."""
    root = Path(__file__).resolve().parent.parent / "precious-plastic-injection"
    module = load_build(root / "build.py")
    result = fr.build(module.d, *module.documents)
    assert (root / "releases" / "injection-box").is_dir()
    assert fr.verify(result, root / "releases") == ()


def test_injection_box_draws_only_the_four_controller_and_sensor_boxes(load_build) -> None:
    """Only -A1/-A2 (10 pins) and -B1/-B2 (2 pins) are generic boxes; every other part has a symbol.

    A part losing its `symbol =` line adds a box here (the can-fail proof is a probe on the heater part, which adds four boxes).
    """
    root = Path(__file__).resolve().parent.parent / "precious-plastic-injection"
    module = load_build(root / "build.py")
    result = fr.build(module.d, *module.documents)
    boxes = [s for page in result.drawings.values() for s in page.symbols if s.key == "generic-box"]
    assert sorted(len(s.texts) for s in boxes) == [2, 2, 10, 10]
