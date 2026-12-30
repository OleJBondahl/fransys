"""A part without an MPN: `mpn` and `manufacturer` go together or are both omitted (GENERIC-PARTS-P1)."""

import fransys_parts
import pytest

from fransys_model.derive import mpn_text
from fransys_model.kernel import freeze
from fransys_model.vocab.tables import parts

_LIBRARY = 'schema = 2\nname = "lib"\nversion = "0.1.0"\ndescription = "d"\n'
_IDENTITY = 'mpn = "X-1"\nmanufacturer = "Demo"\n'
_FIELDS = 'description = "d"\ncategory = "generic"\nclass_code = "X"\n'


def _library(tmp_path, **stems):
    (tmp_path / "parts").mkdir()
    (tmp_path / "library.toml").write_text(_LIBRARY)
    for stem, identity in stems.items():
        (tmp_path / "parts" / f"{stem}.toml").write_text(f"schema = 2\n\n[part]\n{identity}{_FIELDS}")
    return tmp_path


def _codes(root):
    return [f.code for f in fransys_parts.lint(root)]


def test_a_part_with_neither_loads_keyed_by_library_and_stem(tmp_path):
    model = freeze(fransys_parts.load_path(_library(tmp_path, generic="")))
    (part,) = parts(model).values()
    assert (part.mpn, part.manufacturer, part.key) == (None, None, ("part", "lib", "generic"))
    assert mpn_text(part.mpn) == ""


def test_two_parts_without_an_mpn_do_not_clash(tmp_path):
    model = freeze(fransys_parts.load_path(_library(tmp_path, a="", b="")))
    assert sorted(p.key[-1] for p in parts(model).values()) == ["a", "b"]


def test_a_part_with_an_mpn_keeps_its_key(tmp_path):
    model = freeze(fransys_parts.load_path(_library(tmp_path, p=_IDENTITY)))
    (part,) = parts(model).values()
    assert part.key == ("part", "Demo", "X-1")


@pytest.mark.parametrize("identity", ['mpn = "X-1"\n', 'manufacturer = "Demo"\n'])
def test_one_of_the_pair_is_refused(tmp_path, identity):
    assert _codes(_library(tmp_path, p=identity)) == ["FIELD_MISSING"]


@pytest.mark.parametrize("identity", ['mpn = ""\nmanufacturer = ""\n', 'mpn = ""\nmanufacturer = "Demo"\n'])
def test_an_empty_string_is_refused_not_read_as_none(tmp_path, identity):
    assert "FIELD_TYPE" in _codes(_library(tmp_path, p=identity))
