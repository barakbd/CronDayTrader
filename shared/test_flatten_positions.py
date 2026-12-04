import unittest
from decimal import Decimal
from types import SimpleNamespace

from flatten_positions import compute_exposure, safe_close_quantity


def leg(side, qty):
    return SimpleNamespace(side=side, filled_qty=str(qty), status="filled")


def bracket(strategy, symbol, side, qty, legs=()):
    return SimpleNamespace(
        client_order_id=f"{strategy}-{symbol}-20261203-150000",
        parent_order_id=None, order_class="bracket", symbol=symbol, side=side,
        filled_qty=str(qty), legs=list(legs), status="filled",
    )


def close_order(strategy, symbol, side, qty, status="filled", suffix="1"):
    return SimpleNamespace(
        client_order_id=f"EOD-{strategy}-20261203-{symbol}-{suffix}",
        parent_order_id=None, symbol=symbol, side=side, filled_qty=str(qty), status=status,
    )


class FlattenExposureTests(unittest.TestCase):
    def test_remaining_long_exposure_subtracts_bracket_exit_fills(self):
        orders = [bracket("ORB", "SPY", "buy", 10, [leg("sell", 3)])]
        self.assertEqual(compute_exposure(orders, "ORB"), {"SPY": {"buy": Decimal("7")}})

    def test_remaining_short_exposure_subtracts_bracket_exit_fills(self):
        orders = [bracket("VWAP", "QQQ", "sell", 8, [leg("buy", 2)])]
        self.assertEqual(compute_exposure(orders, "VWAP"), {"QQQ": {"sell": Decimal("6")}})

    def test_other_strategy_orders_are_excluded(self):
        self.assertEqual(compute_exposure([bracket("VWAP", "SPY", "buy", 10)], "ORB"), {})

    def test_prior_tagged_flatten_fill_is_subtracted(self):
        orders = [bracket("ORB", "SPY", "buy", 10), close_order("ORB", "SPY", "sell", 4)]
        self.assertEqual(compute_exposure(orders, "ORB"), {"SPY": {"buy": Decimal("6")}})

    def test_partial_flatten_fill_is_subtracted(self):
        orders = [
            bracket("ORB", "SPY", "buy", 10),
            close_order("ORB", "SPY", "sell", 2, status="partially_filled"),
        ]
        self.assertEqual(compute_exposure(orders, "ORB"), {"SPY": {"buy": Decimal("8")}})

    def test_close_quantity_requires_matching_net_position(self):
        self.assertEqual(safe_close_quantity({"buy": Decimal("4")}, "long", "6"), Decimal("4"))
        self.assertIsNone(safe_close_quantity({"buy": Decimal("7")}, "long", "6"))
        self.assertIsNone(safe_close_quantity({"buy": Decimal("4")}, "short", "6"))
        self.assertIsNone(safe_close_quantity(
            {"buy": Decimal("4"), "sell": Decimal("2")}, "long", "6"
        ))


if __name__ == "__main__":
    unittest.main()
