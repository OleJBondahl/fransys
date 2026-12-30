"""The cable block of a document's cable pages: the row the cable drawing pages are cut from."""

from fransys_model.kernel import value


@value
class CableBlockRef:
    """One cable block: its `svgs` key and the part line it carries above it."""

    key: str
    line: str
