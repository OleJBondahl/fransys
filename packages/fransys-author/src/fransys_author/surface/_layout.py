"""Layout hints: `d.layout.profile`, through the engine; `fr.layout.order` is in `_verbs`."""

from typing import TYPE_CHECKING, NoReturn

from fransys_author.surface._removed import refuse_moved
lazy from fransys_author.design import Design as EngineDesign
lazy from fransys_model.layout import ConnectorView

if TYPE_CHECKING:
    from fransys_author.surface.design import Design


class Layout:
    """The drawing hints of one design, each written through the engine.

    Does not draw or place anything itself: every hint only advises the layout engine.
    """

    def __init__(self, engine: EngineDesign) -> None:
        """Hold the engine `Design`; `d.layout` makes these."""
        self._engine = engine

    def profile(self, *, hide_unused_pins: bool | None = None, connector_view: ConnectorView | None = None) -> None:
        """Advise the layout numbers of the model, at most one profile.

        Does not draw anything; a keyword left out keeps its house value.
        """
        self._engine.profile(**{n: v for n, v in (("hide_unused_pins", hide_unused_pins), ("connector_view", connector_view)) if v is not None})

    if not TYPE_CHECKING:

        def __getattr__(self, name: str) -> NoReturn:
            refuse_moved("Layout", name)


class Layouts:
    """The `layout` property of the surface `Design`."""

    @property
    def layout(self: "Design") -> Layout:
        """The drawing hints: `d.layout.profile`.

        Does not draw anything: its hints only advise the layout engine.
        """
        return Layout(self._engine)
