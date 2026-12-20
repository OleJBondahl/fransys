"""A public-surface docstring never cites a spec or decision id (the API text reads alone).

Covers every name in `fransys.__all__` and `fransys_model.derive.__all__`.
"""

from __future__ import annotations

import re

from gate_scan import PACKAGES_ROOT, load_script

lean_api = load_script("fransys_lean_api_ids", "lean_api.py")

_RULING_ID = r"\b(?:R\d{3,5}|KI-\d+)\b"
_ID_SHAPES = (
    (
        r"\(\s*(?:(?:baseline |units |facade |root |model )?spec |root )?"
        r"(?:[A-Z]{1,3}\d+[a-z]?)(?:[ ,./]+(?:[A-Z]{1,3})?\d+[a-z]?)*\s*\)"
    ),
    r"\b[Dd]ecisions? (?:\w+-)?\d{4}",
    r"\b[a-z]+-\d{4}\b",
    r"\b[A-Z]{1,3}\d+\.\d+\b",
    r"\bS\d+ M\d+\b",
    r"\bowner 20\d\d",
    r"\b[Ss]pec\b",
    r"\bDESIGN \d",
    r"\b(?:EN|FD|FS|FR|MS|RW|EA|GUIDE)\d+\b",
    r"\b(?:spec|specs) [A-Z]{1,3}\d+\b",
    r"\b[A-Z]{1,3}\d+(?:, [A-Z]{1,3}\d+)+ ?\)",
    r"\bUNIT-(?:ID|TAGS)\b",
    r"\bUT\d\b",
    r"\bI\d\b",
    r"\bdesign/\w+\.md",
    r"\bboard-unit ruling",
    _RULING_ID,
)
ID_RE = re.compile("|".join(_ID_SHAPES))


def _hits() -> list[str]:
    """`name: line` for each surface docstring line holding an id."""
    surface = lean_api.lean_surface
    found: list[str] = []
    for module in ("fransys", "fransys_model.derive"):
        for entry in surface.resolve_surface_names((module,)):
            node = surface.find_def(surface.module_tree(entry.defining_file), entry.qualname)
            doc = surface.literal_docstring(node)
            if doc is None:
                continue
            found += [f"{entry.name}: {x.strip()}" for x in doc.value.splitlines() if ID_RE.search(x)]
    return found


def test_surface_docstrings_cite_no_spec_or_decision_id():
    assert _hits() == []


def test_the_id_pattern_matches_each_shape_the_sweep_removed():
    """The pattern can fail: it matches every id shape the sweep targeted."""
    samples = [
        "reads from the root (FD5); none",
        "(decision model-0042)",
        "see decision 0033",
        "built once (model-0108)",
        "(units spec U3, U8)",
        "(baseline spec L1)",
        "(L4, R2)",
        "(layout-0107)",
        "(spec F5)",
        "S20 M1 rule",
        "root DESIGN 9",
        "(UNIT-ID I1), default",
        "numbers from (`U`, UT3)",
        "the sole root, I4's amendment",
        "(design/facets.md)",
        "(the board-unit ruling)",
    ]
    assert [s for s in samples if not ID_RE.search(s)] == []
    assert not ID_RE.search("a Q1 coil on strip -X1, `L1:10` sorts after `L1:2`")


_PRIVATE_REF = re.compile(
    r"(?<!\w)(?:docs/(?!contracts/part-file)|internal[/])|\bENGINEER-API\b"
    r"|\b(?:designer|orchestrator|implementer|reviewer)\b",
    re.IGNORECASE,
)


def _public_pages():
    return (*PACKAGES_ROOT.glob("*/README.md"), *PACKAGES_ROOT.glob("*/src/*/guide/*.md"))


def test_guide_pages_and_readmes_cite_no_ruling_or_known_issue_id():
    assert re.findall(_RULING_ID, "(R1490), KI-521, DO0, DI14, DI3, R2") == ["R1490", "KI-521"]
    assert [p.name for p in _public_pages() if re.search(_RULING_ID, p.read_text())] == []


def test_guide_pages_and_readmes_name_no_private_path_role_word_or_spec():
    """The public repo holds no `docs/` or `internal`, so a pointer there dangles."""
    samples = [
        "see `docs/decisions/x.md`",
        "run `{}/scripts/y.py`".format("internal"),
        "the ENGINEER-API spec",
        "the Designer rules",
    ]
    assert [s for s in samples if not _PRIVATE_REF.search(s)] == []
    assert not _PRIVATE_REF.search("see `docs/contracts/part-file.md`; the docs folder")
    assert [p.name for p in _public_pages() if _PRIVATE_REF.search(p.read_text())] == []
