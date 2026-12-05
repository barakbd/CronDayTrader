import unittest
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from flatten_positions import (
    cancel_strategy_orders, compute_exposure, next_close_attempt,
    safe_close_quantity, unmanaged_order_exists, wait_terminal,
)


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


    def test_next_close_attempt_increments_only_matching_session_prefix(self):
        prefix = "EOD-ORB-20261203-SPY-"
        prior = [
            close_order("ORB", "SPY", "sell", 2, suffix="1"),
            close_order("ORB", "SPY", "sell", 1, suffix="2"),
            close_order("ORB", "QQQ", "sell", 1, suffix="1"),
        ]
        self.assertEqual(next_close_attempt(prior, prefix), 3)

    def test_unmanaged_working_order_blocks_symbol(self):
        own = bracket("ORB", "SPY", "buy", 5)
        other = SimpleNamespace(
            client_order_id="manual-order-123", parent_order_id=None,
            symbol="SPY", status="new", legs=[],
        )
        self.assertTrue(unmanaged_order_exists([own, other], "SPY", "ORB"))
        self.assertFalse(unmanaged_order_exists([own], "SPY", "ORB"))

    def test_wait_terminal_accepts_cancel_fill_race(self):
        filled = SimpleNamespace(status="filled")
        class FakeTrading:
            def get_order_by_id(self, order_id):
                return filled
        self.assertIs(wait_terminal(FakeTrading(), "order-1", timeout=0), filled)

    def test_cancel_timeout_blocks_only_affected_symbol(self):
        spy = SimpleNamespace(
            id="spy-order", client_order_id="ORB-SPY-entry", parent_order_id=None,
            symbol="SPY", side="buy", qty="5", status="new", legs=[],
        )
        qqq = SimpleNamespace(
            id="qqq-order", client_order_id="ORB-QQQ-entry", parent_order_id=None,
            symbol="QQQ", side="buy", qty="3", status="new", legs=[],
        )
        class FakeTrading:
            def __init__(self):
                self.cancelled = []
            def cancel_order_by_id(self, order_id):
                self.cancelled.append(order_id)
        trading = FakeTrading()

        def settle(client, order_id, timeout=30):
            if order_id == "spy-order":
                raise RuntimeError("simulated cancel timeout")
            qqq.status = "canceled"
            return qqq

        with patch("flatten_positions.fetch_orders", return_value=[spy, qqq]), \\
             patch("flatten_positions.wait_terminal", side_effect=settle), \\
             patch("flatten_positions.log_event", return_value=True):
            orders, blocked = cancel_strategy_orders(trading, "ORB")

        self.assertEqual(blocked, {"SPY"})
        self.assertEqual(set(trading.cancelled), {"spy-order", "qqq-order"})
        self.assertEqual([o.symbol for o in orders], ["SPY", "QQQ"])


if __name__ == "__main__":
    unittest.main()
