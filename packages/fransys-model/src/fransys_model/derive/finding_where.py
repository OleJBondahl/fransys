"""Where a finding stands, as its message prints it: one sentence for every layer (overview-0003)."""

lazy from collections.abc import Iterable

__all__ = ["finding_where"]


def finding_where(page: int, unit: str | None = None, row: int | None = None, devices: Iterable[str] = ()) -> str:
    """`[set U, ]page P[, row I (devices a, b)]`: where a finding stands, as printed.

    `page` is a printed sheet number, `unit` the set's label, the devices their designations.
    A relay's contacts print its designation once, so each device is named once.
    """
    where = f"page {page}" if unit is None else f"set {unit}, page {page}"
    return where if row is None else f"{where}, row {row} (devices {', '.join(dict.fromkeys(devices))})"
