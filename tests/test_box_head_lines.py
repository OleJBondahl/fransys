"""A generic box's TAG head prints the lines `tag_lines` gives, each from its model fact (R5321, CB4).

The lines, each left out when empty: the designation, the item's authored `description=`, the interface name when it differs,
the MPN only when every function of the item is a connector, the value. The part's catalogue description never prints.
"""

import fransys as fr
from _drawn_pages import drawn_pages
from _model_build_cover import unit_document

from fransys_model.derive import tag_text
from fransys_model.derive.printed_tag import tag_lines
from fransys_model.vocab.tables import functions, items, parts

_OUTPUTS = "Outputs"
_PLUG = "Field plug"


def _built() -> fr.BuildResult:
    d = fr.design("demo_parts")
    cab = d.location("C1", "Cabinet")
    module = d.device("K1", "DEMO-PLC-DO-2", location=cab, description=_OUTPUTS)
    header = d.device("X1", "DEMO-CONN-4P", location=cab, description=_PLUG)
    fr.series(header.x1[1], module.do_1[1], wire=("WH", 0.5))
    fr.series(header.x1[2], module.do_2[2], wire=("WH", 0.5))
    return fr.build(d, unit_document(cab))


def _first_function(model, item):
    return next(f for f, r in functions(model).items() if r.item == item)


def test_a_box_head_prints_the_lines_of_tag_lines_from_the_model_facts() -> None:
    model = _built().model
    texts = {t.text for page in drawn_pages(model).values() for t in page.texts if t.kind == "TAG"}
    by_part = {parts(model)[i.part].mpn: i for i in items(model).values() if i.part}
    module, header = by_part["DEMO-PLC-DO-2"], by_part["DEMO-CONN-4P"]
    module_function, header_function = _first_function(model, module.id), _first_function(model, header.id)
    # the module: designation, then its authored description; its catalogue text and MPN stay off the head (the MPN is a connector's line)
    assert tag_lines(model, module_function, boxed=True) == (tag_text(model, module_function), _OUTPUTS)
    # the connector: designation, authored description, then its MPN (every function of the item is a connector)
    assert tag_lines(model, header_function, boxed=True) == (tag_text(model, header_function), _PLUG, "DEMO-CONN-4P")
    for function in (module_function, header_function):
        assert "\n".join(tag_lines(model, function, boxed=True)) in texts
    catalogue = [parts(model)[i.part].description for i in (module, header) if i.part]
    assert catalogue
    assert not any(d in text for d in catalogue for text in texts)
