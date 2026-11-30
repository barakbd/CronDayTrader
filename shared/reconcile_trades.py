"""Read-only Alpaca reconciliation for strategy trade and position reports.

This module never submits, replaces, or cancels orders. It reads filled bracket
orders and current positions, then writes public, non-sensitive CSV summaries.
"""
import argparse
import csv
import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "docs" / "data"
TRADE_FIELDS = [
    "strategy", "trade_id", "symbol", "side", "entry_time", "entry_price",
    "entry_qty", "exit_qty", "open_qty", "exit_time", "exit_avg_price",
    "status", "realized_pnl_gross",
]
POSITION_FIELDS = [
    "strategy", "as_of_utc", "symbol", "side", "qty", "avg_entry_price",
    "current_price", "unrealized_pnl",
]


def value(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def number(raw, default=0.0):
    try:
        return float(raw) if raw not in (None, "") else default
    except (TypeError, ValueError):
        return default


def order_trade_row(strategy, order):
    """Convert one filled bracket parent and its filled exit legs to a ledger row."""
    order_class = value(order, "order_class")
    if str(order_class).lower().split(".")[-1] != "bracket":
        return None

    entry_qty = number(value(order, "filled_qty"))
    entry_price = number(value(order, "filled_avg_price"))
    if entry_qty <= 0 or entry_price <= 0:
        return None

    side_raw = value(order, "side", "")
    side = str(side_raw).lower().split(".")[-1]
    if side not in ("buy", "sell"):
        return None

    legs = value(order, "legs", None) or []
    exit_qty = 0.0
    exit_notional = 0.0
    exit_times = []
    for leg in legs:
        filled = number(value(leg, "filled_qty"))
        avg = number(value(leg, "filled_avg_price"))
        leg_side = str(value(leg, "side", "")).lower().split(".")[-1]
        if filled > 0 and avg > 0 and leg_side != side:
            exit_qty += filled
            exit_notional += filled * avg
            filled_at = value(leg, "filled_at")
            if filled_at:
                exit_times.append(str(filled_at))

    exit_qty = min(exit_qty, entry_qty)
    open_qty = max(0.0, entry_qty - exit_qty)
    exit_avg = exit_notional / (exit_qty if exit_qty else 1)
    if side == "buy":
        realized = (exit_avg - entry_price) * exit_qty
    else:
        realized = (entry_price - exit_avg) * exit_qty

    if open_qty <= 0:
        status = "closed"
    elif exit_qty > 0:
        status = "partially_closed"
    else:
        status = "open"

    raw_id = str(value(order, "id", "") or value(order, "client_order_id", ""))
    trade_id = hashlib.sha256((strategy + raw_id).encode()).hexdigest()[:16]
    created = value(order, "filled_at") or value(order, "submitted_at") or ""
    return {
        "strategy": strategy,
        "trade_id": trade_id,
        "symbol": value(order, "symbol", ""),
        "side": side,
        "entry_time": str(created),
        "entry_price": f"{entry_price:.4f}",
        "entry_qty": f"{entry_qty:g}",
        "exit_qty": f"{exit_qty:g}",
        "open_qty": f"{open_qty:g}",
        "exit_time": max(exit_times) if exit_times else "",
        "exit_avg_price": f"{exit_avg:.4f}" if exit_qty else "",
        "status": status,
        "realized_pnl_gross": f"{realized:.2f}" if exit_qty else "0.00",
    }


def build_trade_rows(strategy, orders):
    rows = []
    for order in orders:
        row = order_trade_row(strategy, order)
        if row:
            rows.append(row)
        # Nested responses normally include legs on the parent. Ignore standalone
        # child orders so an exit is never mistaken for a new entry.
    return sorted(rows, key=lambda row: (row["entry_time"], row["symbol"]))


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def reconcile(strategy):
    # Imports are local so pure ledger logic can be unit-tested without credentials.
    from alpaca.trading.client import TradingClient
    from alpaca.trading.enums import QueryOrderStatus
    from alpaca.trading.requests import GetOrdersRequest

    key = os.environ["ALPACA_KEY"]
    secret = os.environ["ALPACA_SECRET"]
    client = TradingClient(key, secret, paper=True)

    orders = client.get_orders(
        GetOrdersRequest(status=QueryOrderStatus.ALL, limit=500, nested=True)
    )
    trades = build_trade_rows(strategy, orders)

    positions = []
    as_of = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for position in client.get_all_positions():
        qty = number(value(position, "qty"))
        if qty == 0:
            continue
        positions.append({
            "strategy": strategy,
            "as_of_utc": as_of,
            "symbol": value(position, "symbol", ""),
            "side": str(value(position, "side", "")).lower().split(".")[-1],
            "qty": f"{qty:g}",
            "avg_entry_price": f"{number(value(position, 'avg_entry_price')):.4f}",
            "current_price": f"{number(value(position, 'current_price')):.4f}",
            "unrealized_pnl": f"{number(value(position, 'unrealized_pl')):.2f}",
        })

    write_csv(DATA_DIR / f"{strategy.lower()}_trades.csv", TRADE_FIELDS, trades)
    write_csv(DATA_DIR / f"{strategy.lower()}_positions.csv", POSITION_FIELDS, positions)
    print(f"{strategy}: wrote {len(trades)} trade rows and {len(positions)} open positions")


def main():
    parser = argparse.ArgumentParser(description="Read-only paper-trade reconciliation")
    parser.add_argument("--strategy", choices=("ORB", "VWAP"), required=True)
    args = parser.parse_args()
    reconcile(args.strategy)


if __name__ == "__main__":
    main()
