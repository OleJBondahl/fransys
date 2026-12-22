"""`ItemRole.terminal` is set on the terminal kind only; its agreement with `item_kind` on a model is the MODEL stage contract."""

from fransys_model.derive import ItemKind
from fransys_model.vocab.roles import ITEM_ROLES


def test_only_the_terminal_row_sets_the_flag() -> None:
    """Catches a second kind carrying `terminal` in the table."""
    assert [k for k, r in ITEM_ROLES.items() if r.terminal] == [ItemKind.TERMINAL]
