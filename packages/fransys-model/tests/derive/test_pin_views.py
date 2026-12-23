"""`template_gender`: a function template's connector gender."""

from plant import Plant

from fransys_model.derive import template_gender


def test_a_template_without_a_connector_facet_has_no_gender() -> None:
    assert template_gender(Plant().model(), None) is None
