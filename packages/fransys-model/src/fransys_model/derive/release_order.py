"""The one order of unit releases and of history entries."""

type ReleaseOrder = tuple[int, int]


def release_order(version: int, revision: int) -> ReleaseOrder:
    """`(version, revision)`: the ONE order of unit releases and of history entries.

    Two ints, never the printed text (`"1.10"` would sort before `"1.9"`).
    """
    return (version, revision)


def same_version(previous: tuple[str, int], current: tuple[str, int]) -> bool:
    """Whether two releases, each `(name, version)`, are the same; `revision` is never compared."""
    return previous == current
