"""A part file's top-level `links` (R5391 item 5): a conductive link between ports of two functions.

Built from a one-part tmp library; the wired closure is read through `net_of`.
"""

import fransys_parts
import pytest
from fransys_author.design import Design
from fransys_parts import PartLibraryError
from part_roots import part_root
from root_library import freeze

from fransys_model.derive import link_role, net_of
from fransys_model.kernel import Severity, merge
from fransys_model.vocab import InternalLink, TerminalTemplate

_HEAD = 'schema = 2\n\n[part]\nmpn = "X-1"\nmanufacturer = "Demo"\ndescription = "d"\ncategory = "generic"\nclass_code = "X"\n'
_TWO = """
[[function]]
name = "one"
kind = "actuator"
ports = [{ name = "1", role = "generic" }, { name = "2", role = "generic" }]

[[function]]
name = "two"
kind = "actuator"
ports = [{ name = "3.1", role = "generic" }, { name = "4", role = "generic" }]
"""
_LINKS = 'links = [{ a = "one.2", b = "two.3.1", kind = "conductive" }]\n'


def _text(links=_LINKS, body=_TWO):
    return _HEAD.replace("\n[part]", f"\n{links}\n[part]", 1) + body


def _line(draft, record):
    origin = draft.origin_of(record.id)
    assert origin is not None
    return origin.line


def _lint(tmp_path, links=_LINKS, body=_TWO):
    return fransys_parts.lint(part_root(tmp_path, _text(links, body)))


def test_a_cross_link_lints_clean_and_loads_one_record_at_the_authored_line(tmp_path):
    root = part_root(tmp_path, _text())
    assert fransys_parts.lint(root) == ()
    draft = fransys_parts.load_path(root)
    (link,) = (r for r in draft.records() if isinstance(r, InternalLink))
    names = {r.id: (r.function, r.name) for r in draft.records() if isinstance(r, TerminalTemplate)}
    assert link.key == ("part", "Demo", "X-1", "link", "one", "2", "two", "3.1")
    assert sorted(names[end][1] for end in (link.a, link.b)) == ["2", "3.1"]
    assert names[link.a][0] != names[link.b][0]
    assert _line(draft, link) == 3


@pytest.mark.parametrize(
    ("links", "code"),
    [
        ('links = [{ a = "one.2", b = "two.3.1", kind = "switched" }]', "ENUM_VALUE"),
        ('links = [{ a = "one.2", b = "two.9", kind = "conductive" }]', "LINK_TERMINAL_UNKNOWN"),
        ('links = [{ a = "none.2", b = "two.4", kind = "conductive" }]', "LINK_TERMINAL_UNKNOWN"),
        ('links = [{ a = "2", b = "two.4", kind = "conductive" }]', "LINK_TERMINAL_UNKNOWN"),
        ('links = [{ a = "one.2", b = "one.2", kind = "conductive" }]', "LINK_SELF"),
        ('links = [{ a = "one.1", b = "one.2", kind = "conductive" }]', "LINK_SELF"),
        ('links = [{ a = "one.2", b = "two.4", kind = "conductive" }, { a = "two.4", b = "one.2", kind = "conductive" }]', "LINK_DUPLICATE"),
        ('links = [{ a = "one.2", b = "two.4" }]', "FIELD_MISSING"),
        ('links = [{ a = "one.2", b = "two.4", kind = "conductive", rest = "open" }]', "FIELD_UNKNOWN"),
        ('links = "x"', "FIELD_TYPE"),
    ],
)
def test_a_bad_cross_link_is_an_error_finding_and_load_raises(tmp_path, links, code):
    found = {f.code: f for f in _lint(tmp_path, links)}
    assert found[code].severity is Severity.ERROR
    with pytest.raises(PartLibraryError):
        fransys_parts.load_path(part_root(tmp_path, _text(links)))


def test_a_switched_cross_link_names_the_function_links_as_the_fix(tmp_path):
    (finding,) = _lint(tmp_path, 'links = [{ a = "one.2", b = "two.4", kind = "switched" }]')
    assert "inside one function" in finding.message


def test_a_function_name_with_a_dot_is_refused(tmp_path):
    body = _TWO.replace('name = "two"', 'name = "t.w"')
    found = {f.code: f for f in _lint(tmp_path, "", body)}
    assert found["FIELD_TYPE"].severity is Severity.ERROR


def test_a_second_link_entry_on_its_own_line_takes_its_own_line(tmp_path):
    links = 'links = [\n    { a = "one.2", b = "two.4", kind = "conductive" },\n    { a = "one.1", b = "two.3.1", kind = "conductive" },\n]'
    draft = fransys_parts.load_path(part_root(tmp_path, _text(links)))
    lines = sorted(_line(draft, r) for r in draft.records() if isinstance(r, InternalLink))
    assert lines == [4, 5]


def test_a_cross_link_joins_the_two_functions_ports_into_one_net(tmp_path):
    library = fransys_parts.load_path(part_root(tmp_path, _text()))
    d = Design(library)
    item = d.item("X-1", name="d1")
    model = freeze(merge(library, d.draft()))
    net = net_of(model, item[2].id)
    assert net is not None
    assert {item[2].id, getattr(item, "3.1").id} <= set(net.ports)
    assert item[4].id not in net.ports
    (link,) = (r for r in model.tables["internal_link"].values() if isinstance(r, InternalLink))
    assert link_role(model, link.id).joins_net
