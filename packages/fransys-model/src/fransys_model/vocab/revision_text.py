"""The one printed form of a revision.

Lives in `vocab`, not `derive`, because `checks.revisions` names a revision in its
messages and `vocab` never imports `derive`; `derive.revision_text` re-exports it and every
other caller imports it from there (the pattern of `derive.closure` and `derive.external`).
"""


def revision_text(version: int, revision: int) -> str:
    """The revision as printed: `f"{version}.{revision}"`, `1.1`, `2.1`, `1.10`.

    The identity form: file and export names and messages name a revision by it. The configured
    label of a title block or drawing text is `revision_label`, a second fact.
    """
    return f"{version}.{revision}"
