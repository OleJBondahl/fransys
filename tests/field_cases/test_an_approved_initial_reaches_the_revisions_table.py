"""Field case: `d.revision(approved=)` is an authoring keyword no other case passes by name (R3997, `ceilings.toml` `[authoring_keywords_unused]`).
The bug: none; the case keeps the keyword covered, so its value must reach the revision history the table prints."""

import fransys as fr

from fransys_model import derive


def test_the_approved_initials_reach_the_revisions_table() -> None:
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="d")
    d.revision(1, date="2026-01-02", text="First issue", created="XX", checked="YY", approved="EF")
    (row,) = derive.revision_history(fr.build(d).model)
    assert (row.created, row.checked, row.approved) == ("XX", "YY", "EF")
