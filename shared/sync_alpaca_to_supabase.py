"""Synchronize both Alpaca paper accounts into the shared Supabase tables.

This is read-only with respect to Alpaca: it retrieves broker orders, market
marks, and account balances, then writes the reconciled records to Supabase.
It never submits, replaces, or cancels orders.
"""
import os
import sys

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.reconcile_trades import reconcile
from shared.publish_account_snapshot import snapshot

STRATEGIES = ("ORB", "VWAP")


def sync_all() -> int:
    required = ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")
    missing = [name for name in required if not os.environ.get(name)]
    for strategy in STRATEGIES:
        for suffix in ("KEY", "SECRET"):
            name = f"ALPACA_{suffix}_{strategy}"
            if not os.environ.get(name):
                missing.append(name)
    if missing:
        raise RuntimeError("Missing required environment variables: " + ", ".join(missing))

    failures = []
    for strategy in STRATEGIES:
        os.environ["ALPACA_KEY"] = os.environ[f"ALPACA_KEY_{strategy}"]
        os.environ["ALPACA_SECRET"] = os.environ[f"ALPACA_SECRET_{strategy}"]
        for operation, action in (
            ("trade/position reconciliation", lambda: reconcile(strategy)),
            ("account snapshot", lambda: snapshot(strategy)),
        ):
            try:
                action()
            except Exception as exc:
                failures.append(f"{strategy} {operation}: {type(exc).__name__}: {exc}")
                print(f"ERROR: {failures[-1]}", file=sys.stderr)

    if failures:
        print("Alpaca-to-Supabase sync completed with errors:", file=sys.stderr)
        for failure in failures:
            print(f" - {failure}", file=sys.stderr)
        return 1

    print("Alpaca-to-Supabase sync completed for ORB and VWAP.")
    return 0


if __name__ == "__main__":
    raise SystemExit(sync_all())
