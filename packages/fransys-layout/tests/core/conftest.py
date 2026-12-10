"""Shared core-test values: the one marker box the core tests pass in (layout-0305)."""

import pytest
from options_fixtures import core_options, tag_tables
from turn_fixtures import marker_views, plain_boxes

from fransys_layout.core.values import Box, Options

# The reference-marker symbol's keepout_box ((0, -1), (6, 1) in M) at 8 grid units to the M.
# fransys_el computes the real one from symdef; the core types no size of its own.
MARKER_BOX = Box(0, -8, 48, 16)
# Its eight views, turned by symdef (SB4); the layer measures the real ones.
MARKER = marker_views(MARKER_BOX)
NO_MARKERS = plain_boxes(marker_views(Box(0, 0, 0, 0)))  # no room kept: tests that plant no marker
MARKERS = plain_boxes(MARKER)  # every kind, at any pin, the one plain box
TAGS = tag_tables(MARKERS[None, "tag"])  # the tag fields of `Options` for it


@pytest.fixture
def marker_options() -> Options:
    return core_options(
        marker_boxes=MARKERS,
    )
