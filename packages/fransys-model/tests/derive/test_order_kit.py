"""`order_kit`: each ordering function orders as its old inline `sorted`, `min` or `max` did."""

from fransys_model.derive.order_kit import pin_items_in_order


def test_pin_items_ascend() -> None:
    assert pin_items_in_order({"b": 1, "a": 2}) == [("a", 2), ("b", 1)]
