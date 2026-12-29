"""A box part of our own, planted in a library of its own: a part-less device is by others and hides its spare pins."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def planted_box(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, pins: tuple[str, ...]) -> str:
    """The library name to hand `fr.design`; sys.modules caches by it, so no other test may use NAME."""
    package = tmp_path / name
    (package / "parts").mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "library.toml").write_text(f'schema = 2\nname = "{name}"\nversion = "0.1.0"\ndescription = "Planted"\n', encoding="utf-8")
    ports = ", ".join(f'{{ name = "{p}", role = "generic" }}' for p in pins)
    part = 'schema = 2\n\n[part]\nmpn = "PLANT-BOX"\nmanufacturer = "Plant"\ndescription = "Planted box"\ncategory = "generic"\nclass_code = "U"\n'
    function = f'\n[[function]]\nname = "f"\nkind = "generic"\nports = [{ports}]\n'
    (package / "parts" / "box.toml").write_text(part + function, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    return name
