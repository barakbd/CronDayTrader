"""Publish a minimal, read-only Alpaca paper-account snapshot.

Only balances/performance figures and a timestamp are written. No account IDs,
credentials, positions, or raw broker payloads are persisted.
"""
import csv
import os
from datetime import datetime, timezone
from pathlib import Path

from alpaca.trading.client import TradingClient

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "docs" / "data"
FIELDS = [
    "strategy", "cash", "equity", "buying_power", "portfolio_value",
    "last_equity", "daily_pnl", "as_of_utc",
]


def snapshot(strategy: str) -> None:
    client = TradingClient(
        os.environ["ALPACA_KEY"],
        os.environ["ALPACA_SECRET"],
        paper=True,
    )
    account = client.get_account()

    def amount(field: str) -> float:
        raw = getattr(account, field, None)
        if raw is None:
            raise RuntimeError(f"Alpaca account response missing {field}")
        return float(raw)

    equity = amount("equity")
    last_equity = amount("last_equity")
    row = {
        "strategy": strategy,
        "cash": f"{amount('cash'):.2f}",
        "equity": f"{equity:.2f}",
        "buying_power": f"{amount('buying_power'):.2f}",
        "portfolio_value": f"{amount('portfolio_value'):.2f}",
        "last_equity": f"{last_equity:.2f}",
        "daily_pnl": f"{equity - last_equity:.2f}",
        "as_of_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path = DATA_DIR / f"{strategy.lower()}_account.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerow(row)
    print(f"{strategy}: wrote public account balance snapshot (values only)")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Read-only Alpaca account snapshot")
    parser.add_argument("--strategy", choices=("ORB", "VWAP"), required=True)
    snapshot(parser.parse_args().strategy)
