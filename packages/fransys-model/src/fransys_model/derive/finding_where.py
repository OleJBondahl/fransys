"""Where a finding stands, as its message prints it: one sentence for every layer (overview-0003)."""

lazy from collections.abc import Iterable

__all__ = ["finding_where"]


def finding_where(page: int, unit: str | None = None, row: int | None = None, devices: Iterable[str] = (), other_page: int | None = None) -> str:
    """`[set U, ]page P[ (the rest on page Q)][, row I (devices a, b)]`: where a finding stands, as printed.

    `page` and `other_page` are printed sheet numbers, `unit` the set's label, the devices their designations.
    A relay's contacts print its designation once, so each device is named once.
    """
    where = f"page {page}" if unit is None else f"set {unit}, page {page}"
    where = where if other_page is None else f"{where} (the rest on page {other_page})"
    return where if row is None else f"{where}, row {row} (devices {', '.join(dict.fromkeys(devices))})"
