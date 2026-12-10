"""The row of `pole_gangs`: one group drawn as one multi-pole symbol."""

from fransys_model.kernel import value
lazy from fransys_model.kernel import Id
lazy from fransys_model.vocab.core import Function, Port


@value
class PolePort:
    """One port of a gang and the pole it is: member k's ports are pole k."""

    port: Id[Port]
    pole: int


@value
class PoleGang:
    """A gang whose members are all drawn: `lead` draws it, member k is pole k."""

    lead: Id[Function]
    members: tuple[Id[Function], ...]
    poles: int
    pole_of: tuple[PolePort, ...]
