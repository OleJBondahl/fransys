"""The ports each scope collects per net key; the draft gets each `Node` on hand-over (model-0236)."""

from dataclasses import replace
from typing import TYPE_CHECKING

from fransys_model.kernel import make_id
from fransys_model.vocab import Node

from ._earth_net import earth_net
from .errors import AuthorError

if TYPE_CHECKING:
    from fransys_model.kernel import AuthoringKey, Draft, Id, Origin
    from fransys_model.vocab import Terminal

_WITH_NET = "a PE net beside fr.earth in one scope: fr.earth is the scope's one PE net, so join every PE pin with fr.earth"


class _Entry:
    """One net: its prototype `Node` (no ports), its ports in call order without repeats, and the origin of its first call."""

    def __init__(self, proto: Node, origin: Origin, *, earth: bool) -> None:
        self.proto = proto
        self.origin = origin
        self.earth = earth
        self.ports: dict[Id[Terminal], None] = {}
        self.written = False


class Nodes:
    """Per net key, the ports of every `node=` of a series and `fr.earth` naming it: one `Node`, built when the draft is given out.

    A later call that adds a pin to a given-out net, or any `fr.earth`, would be lost, so it raises.
    A scope's `PE` net comes from `fr.earth` or is declared, never both.
    """

    def __init__(self) -> None:
        """Start with no net."""
        self._entries: dict[AuthoringKey, _Entry] = {}
        self.closed = False

    def collect(
        self,
        proto: Node,
        ports: tuple[Id[Terminal], ...],
        origin: Origin,
        *,
        earth: bool = False,
    ) -> None:
        """Add `ports` to the net `key`; raises on a clash of facts, or a pin the draft already left out."""
        if earth and self.closed:
            msg = "fr.earth came after the draft was read (fr.build or d.draft()): make every fr.earth call first"
            raise AuthorError(msg)
        entry = self._entries.setdefault(proto.key, _Entry(proto, origin, earth=earth))
        if entry.earth != earth:
            raise AuthorError(_WITH_NET)
        if entry.proto != proto:
            msg = (
                f"net {proto.name!r} is named twice in one scope with a different class or potential; "
                "give both calls one class and potential, or name the second net differently"
            )
            raise AuthorError(msg)
        if entry.written and not set(ports) <= set(entry.ports):
            msg = f"net {proto.name!r} got a new pin after the draft was read (fr.build or d.draft()): name every pin of a net first"
            raise AuthorError(msg)
        entry.ports.update(dict.fromkeys(ports))

    def refuse_declared(self, key: AuthoringKey) -> None:
        """Raise when the scope's PE net `key` is declared and `fr.earth` already collects for it."""
        if key in self._entries:
            raise AuthorError(_WITH_NET)

    def earth(self, key: AuthoringKey, ports: tuple[Id[Terminal], ...], origin: Origin, draft: Draft) -> None:
        """Add `fr.earth` ports to the scope's PE net `key`; raises when a PE net was declared in the scope."""
        if key not in self._entries and draft.record_of(make_id(Node, key)) is not None:
            raise AuthorError(_WITH_NET)
        self.collect(earth_net(key, ()), ports, origin, earth=True)

    def nodes(self) -> tuple[tuple[Node, Origin], ...]:
        """Each net with the origin of its first call, its id fixed when its first call made it; closes the set."""
        self.closed = True
        found = []
        for entry in self._entries.values():
            net = replace(entry.proto, ports=tuple(entry.ports))
            entry.written = True
            found.append((net, entry.origin))
        return tuple(found)
