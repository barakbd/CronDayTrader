import unittest
from types import SimpleNamespace

from reconcile_trades import order_trade_row


def order(side, legs):
    return SimpleNamespace(
        order_class="bracket",
        filled_qty="10",
        filled_avg_price="100",
        side=side,
        symbol="SPY",
        id="sample-order-id",
        filled_at="2026-11-29T15:00:00Z",
        legs=legs,
    )


def leg(side, qty, price, when="2026-11-29T16:00:00Z"):
    return SimpleNamespace(
        side=side, filled_qty=str(qty), filled_avg_price=str(price), filled_at=when
    )


class ReconcileTests(unittest.TestCase):
    def test_long_closed_trade_profit(self):
        row = order_trade_row("ORB", order("buy", [leg("sell", 10, 102)]))
        self.assertEqual(row["status"], "closed")
        self.assertEqual(row["realized_pnl_gross"], "20.00")
        self.assertEqual(row["open_qty"], "0")

    def test_short_closed_trade_profit(self):
        row = order_trade_row("VWAP", order("sell", [leg("buy", 10, 98)]))
        self.assertEqual(row["realized_pnl_gross"], "20.00")

    def test_partial_exit(self):
        row = order_trade_row("ORB", order("buy", [leg("sell", 4, 99)]))
        self.assertEqual(row["status"], "partially_closed")
        self.assertEqual(row["realized_pnl_gross"], "-4.00")
        self.assertEqual(row["open_qty"], "6")

    def test_unfilled_parent_is_ignored(self):
        parent = order("buy", [])
        parent.filled_qty = "0"
        self.assertIsNone(order_trade_row("ORB", parent))

    def test_non_bracket_is_ignored(self):
        parent = order("buy", [])
        parent.order_class = "simple"
        self.assertIsNone(order_trade_row("ORB", parent))


if __name__ == "__main__":
    unittest.main()
