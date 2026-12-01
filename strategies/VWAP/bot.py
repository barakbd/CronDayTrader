"""VWAP mean-reversion paper strategy.

Wait for price to stretch from session VWAP, then turn back toward VWAP
while remaining on the stretched side. The target is VWAP; stop is beyond
the recent swing extreme. Paper trading only.
"""
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import yaml
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, TimeInForce, QueryOrderStatus
from alpaca.trading.requests import LimitOrderRequest, StopLossRequest, TakeProfitRequest, GetOrdersRequest
from signals import classify_signal, valid_bracket

NY = ZoneInfo("America/New_York")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from shared.supabase_store import insert_strategy_event
with open(os.path.join(ROOT, "shared", "symbols.yml"), encoding="utf-8") as f:
    CFG = yaml.safe_load(f)

SYMBOLS = CFG["symbols"]
RISK_USD = float(CFG.get("risk_per_trade_usd", 100))
MAX_QTY = int(CFG.get("max_shares", 500))
MIN_RR = float(CFG.get("min_reward_to_risk", 1.0))
DEVIATION_PCT = float(CFG.get("vwap_deviation_pct", 0.003))
KEY, SECRET = os.environ["ALPACA_KEY"], os.environ["ALPACA_SECRET"]
trading = TradingClient(KEY, SECRET, paper=True)
data = StockHistoricalDataClient(KEY, SECRET)
def log(symbol, event, side="", qty="", entry="", stop="", target="", note=""):
    """Persist a strategy decision event directly to Supabase."""
    now = datetime.now(NY)
    row = dict(strategy="VWAP", timestamp_ny=now.isoformat(timespec="seconds"),
               date=now.strftime("%Y-%m-%d"), symbol=symbol, event=event, side=side,
               qty=qty or None, entry=entry or None, stop=stop or None,
               target=target or None, note=note)
    try:
        event_id = insert_strategy_event(row)
        print(f"Supabase strategy event saved: {event_id} ({event}, {symbol})")
    except Exception as exc:
        print(f"WARNING: strategy event was not persisted ({type(exc).__name__}): {exc}")

def get_session_bars(symbol, start, end):
    req = StockBarsRequest(symbol_or_symbols=symbol, timeframe=TimeFrame.Minute,
                           start=start, end=end, feed="iex")
    frame = data.get_stock_bars(req).df
    if frame.empty: return frame
    if getattr(frame.index, "nlevels", 1) > 1:
        frame = frame.xs(symbol, level="symbol")
    frame.index = frame.index.tz_convert(NY)
    return frame.sort_index()

def vwap(frame):
    typical = (frame["high"] + frame["low"] + frame["close"]) / 3
    volume = frame["volume"].astype(float)
    total = volume.sum()
    return float((typical * volume).sum() / total) if total else float("nan")

def main():
    now = datetime.now(NY)
    if now.weekday() >= 5 or not trading.get_clock().is_open:
        print("Market is closed; exiting.")
        return
    start = now.replace(hour=9, minute=30, second=0, microsecond=0)
    if now < now.replace(hour=10, minute=0, second=0, microsecond=0):
        print("VWAP strategy starts at 10:00 a.m. New York time.")
        return
    orders = trading.get_orders(GetOrdersRequest(status=QueryOrderStatus.ALL, after=start))
    already = {o.symbol for o in orders}
    for symbol in SYMBOLS:
        if symbol in already:
            log(symbol, "skipped", note="Symbol already has an order today")
            continue
        frame = get_session_bars(symbol, start, now)
        if len(frame) < 10:
            log(symbol, "skipped", note="Insufficient session bars")
            continue
        current_vwap = vwap(frame)
        previous_vwap = vwap(frame.iloc[:-1])
        last, prev = frame.iloc[-1], frame.iloc[-2]
        close, previous_close = float(last.close), float(prev.close)
        side = classify_signal(previous_close, close, previous_vwap, current_vwap, DEVIATION_PCT)
        if side is None:
            log(symbol, "no_setup", note=f"Close {close:.2f}; VWAP {current_vwap:.2f}")
            continue
        entry = close
        if side == "buy":
            stop = float(frame.tail(5).low.min()) - 0.02
        else:
            stop = float(frame.tail(5).high.max()) + 0.02
        target = current_vwap
        if not valid_bracket(side, entry, stop, target, MIN_RR):
            log(symbol, "skipped", side, "", f"{entry:.2f}", f"{stop:.2f}", f"{target:.2f}",
                f"Bracket invalid or reward/risk below {MIN_RR:.2f}")
            continue
        risk = entry - stop if side == "buy" else stop - entry
        qty = min(MAX_QTY, int(RISK_USD / risk)) if risk > 0 else 0
        if qty < 1:
            log(symbol, "skipped", side, qty, f"{entry:.2f}", f"{stop:.2f}", f"{target:.2f}", "Quantity below one share")
            continue
        trading.submit_order(LimitOrderRequest(
            symbol=symbol, qty=qty,
            side=OrderSide.BUY if side == "buy" else OrderSide.SELL,
            time_in_force=TimeInForce.DAY, limit_price=round(entry, 2),
            client_order_id=f"VWAP-{symbol}-{now.strftime('%Y%m%d-%H%M%S')}",
            order_class="bracket",
            take_profit=TakeProfitRequest(limit_price=round(target, 2)),
            stop_loss=StopLossRequest(stop_price=round(stop, 2))))
        log(symbol, "order_placed", side, qty, f"{entry:.2f}", f"{stop:.2f}", f"{target:.2f}",
            f"VWAP reversion; session VWAP {current_vwap:.2f}")
    print("VWAP scan complete. Decision events were sent directly to Supabase when configured.")

if __name__ == "__main__":
    main()
