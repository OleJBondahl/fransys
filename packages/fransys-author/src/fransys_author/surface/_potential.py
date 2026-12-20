"""The ports a series joins between neighbouring elements (SERIES-GAPS S2)."""

from itertools import pairwise
from typing import TYPE_CHECKING, NamedTuple

from fransys_author.surface._pairing import SeriesBridge, label_of, pair
lazy from fransys_author.handles import Terminal

if TYPE_CHECKING:
    from collections.abc import Sequence

    from fransys_author.surface._pairing import Ends
    from fransys_model.kernel import Id
    from fransys_model.vocab import Terminal as ModelTerminal

type PortId = Id[ModelTerminal]


class Hop(NamedTuple):
    """The ports joined between element `a` and element `b`; a cable between makes no wire."""

    a: int
    b: int
    pairs: list[tuple[Terminal, Terminal]]
    made: bool
    width: int  # the poles of one conductor group: pair `n` is pole `n % width`, and a loop is one net per pole


def hops(elements: Sequence[object], found: list[list[Ends]]) -> list[Hop]:
    """Every join of neighbouring elements; a cable joins the elements on its two sides."""
    joins: list[Hop] = []
    for i in range(len(elements) - 1):
        if isinstance(elements[i], SeriesBridge):
            continue
        j = i + 2 if isinstance(elements[i + 1], SeriesBridge) else i + 1
        earlier, later = found[i], found[j]
        names = (label_of(elements[i]), label_of(elements[j]))
        chain = [(a.load, b.load) for a, b in pairwise(earlier)]  # a loop: the earlier group's loads in a chain,
        chain.append((earlier[-1].load, later[0].line))  # its last load to the first line,
        chain += [(a.line, b.line) for a, b in pairwise(later)]  # the later group's lines in a chain
        pairs = [xy for src, dst in chain for xy in pair(src, dst, names)]
        joins.append(Hop(i, j, pairs, made=j == i + 1, width=max(1, len(earlier[0].load))))
    return joins


def reached(found: list[list[Ends]]) -> set[PortId]:
    """Every port of the ends of the elements found: a power path leaves its whole elements powered."""
    return {one.port.id for ends in found for end in ends for side in (end.load, end.line) for one in side}
