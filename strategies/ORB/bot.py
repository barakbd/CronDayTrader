import json
import os
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import io
import yaml
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, TimeInForce, QueryOrderStatus
from alpaca.trading.requests import (
    LimitOrderRequest, StopLossRequest, TakeProfitRequest, GetOrdersRequest,
)

NY = ZoneInfo("America/New_York")
HERE = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(os.path.dirname(HERE), "..", "shared", "symbols.yml")) as f:
    CONFIG = yaml.safe_load(f)

SYMBOLS = CONFIG["symbols"]
RISK_USD = float(CONFIG.get("risk_per_trade_usd", 100))
MIN_RR = float(CONFIG.get("min_reward_to_risk", 1.0))
MAX_QTY = int(CONFIG.get("max_shares", 500))

KEY = os.environ["ALPACA_KEY"]
SECRET = os.environ["ALPACA_SECRET"]

trading = TradingClient(KEY, SECRET, paper=True)
data = StockHistoricalDataClient(KEY, SECRET)


def now_ny():
    return datetime.now(NY)


def at(hour, minute):
    return now_ny().replace(hour=hour, minute=minute, second=0, microsecond=0)


def sleep_until(target):
    while now_ny() < target:
        time.sleep(min(30, max(1, (target - now_ny()).total_seconds())))


def get_bars(symbol, start, end):
    req = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=TimeFrame.Minute,
        start=start,
        end=end,
        feed="iex",
    )
    df = data.get_stock_bars(req).df
    if df.empty:
        return df
    df = df.reset_index(level=0, drop=True)
    df.index = df.index.tz_convert(NY)
    return df


LOG_NAME = "orb_results.csv"
LOG_HEADER = "date,symbol,event,side,qty,entry,stop,target,note\n"
log_rows = []


def log(symbol, event, side="", qty="", entry="", stop="", target="", note=""):
    day = now_ny().strftime("%Y-%m-%d")
    log_rows.append(f"{day},{symbol},{event},{side},{qty},{entry},{stop},{target},{note}\n")


def upload_log():
    """Append today's rows to one running CSV in the shared Drive folder."""
    creds_json = os.environ.get("GDRIVE_CREDENTIALS")
    folder_id = os.environ.get("GDRIVE_FOLDER_ID")
    if not creds_json or not folder_id or not log_rows:
        print("Drive logging skipped (no credentials or nothing to log).")
        return
    try:
        creds = Credentials.from_service_account_info(
            json.loads(creds_json),
            scopes=["https://www.googleapis.com/auth/drive"],
        )
        drive = build("drive", "v3", credentials=creds)
        found = drive.files().list(
            q=f"name='{LOG_NAME}' and '{folder_id}' in parents and trashed=false",
            fields="files(id)",
        ).execute().get("files", [])
        old = ""
        if found:
            old = drive.files().get_media(fileId=found[0]["id"]).execute().decode()
        text = (old or LOG_HEADER) + "".join(log_rows)
        media = MediaIoBaseUpload(io.BytesIO(text.encode()), mimetype="text/csv")
        if found:
            drive.files().update(fileId=found[0]["id"], media_body=media).execute()
        else:
            drive.files().create(
                body={"name": LOG_NAME, "parents": [folder_id]}, media_body=media
            ).execute()
        print("Results uploaded to Drive.")
    except Exception as e:
        print(f"Drive upload failed: {e}")


def traded_symbols_today():
    orders = trading.get_orders(
        GetOrdersRequest(status=QueryOrderStatus.ALL, after=at(0, 0))
    )
    return {o.symbol for o in orders}


def find_setup(bars, orb_high, orb_low):
    """Return (side, entry, stop, target) or None.

    Long: price touched the ORB low, a bearish fair value gap formed, and a
    later candle closed above its top (inverse gap). Entry is the top of the
    gap, stop is just below the gap wick, target is the ORB high.
    Short is the mirror image at the ORB high.
    """
    rows = list(bars.itertuples())
    touched_low = False
    touched_high = False
    for i in range(2, len(rows)):
        touched_low = touched_low or rows[i].low <= orb_low
        touched_high = touched_high or rows[i].high >= orb_high
        for j in range(2, i):
            a, c = rows[j - 2], rows[j]
            if touched_low and a.low > c.high and rows[i].close > a.low:
                entry, stop, target = a.low, c.low - 0.02, orb_high
                if entry < target and entry > stop:
                    return ("buy", entry, stop, target)
            if touched_high and a.high < c.low and rows[i].close < a.high:
                entry, stop, target = a.high, c.high + 0.02, orb_low
                if entry > target and entry < stop:
                    return ("sell", entry, stop, target)
    return None


def place_trade(symbol, setup):
    side, entry, stop, target = setup
    risk = abs(entry - stop)
    reward = abs(target - entry)
    if risk <= 0 or reward / risk < MIN_RR:
        print(f"{symbol}: skipped, reward to risk too low")
        log(symbol, "skipped", side, "", f"{entry:.2f}", f"{stop:.2f}", f"{target:.2f}", "reward to risk too low")
        return False
    qty = min(MAX_QTY, int(RISK_USD / risk))
    if qty < 1:
        print(f"{symbol}: skipped, quantity under 1")
        log(symbol, "skipped", side, 0, f"{entry:.2f}", f"{stop:.2f}", f"{target:.2f}", "quantity under 1")
        return False
    print(f"{symbol}: {side} {qty} at {entry:.2f}, stop {stop:.2f}, target {target:.2f}")
    trading.submit_order(
        LimitOrderRequest(
            symbol=symbol,
            qty=qty,
            side=OrderSide.BUY if side == "buy" else OrderSide.SELL,
            time_in_force=TimeInForce.DAY,
            limit_price=round(entry, 2),
            order_class="bracket",
            take_profit=TakeProfitRequest(limit_price=round(target, 2)),
            stop_loss=StopLossRequest(stop_price=round(stop, 2)),
        )
    )
    log(symbol, "order_placed", side, qty, f"{entry:.2f}", f"{stop:.2f}", f"{target:.2f}", "bracket limit order")
    return True


def main():
    t = now_ny()
    if t.weekday() >= 5:
        print("Weekend, exiting.")
        return
    if t < at(9, 0):
        print("More than 30 minutes before the open, exiting.")
        return
    if t > at(11, 0):
        print("Too late to start, exiting.")
        return
    clock = trading.get_clock()
    if not clock.is_open and t > at(9, 30):
        print("Market closed today, exiting.")
        return

    done = traded_symbols_today()
    pending = [s for s in SYMBOLS if s not in done]
    if not pending:
        print("All symbols already traded today, exiting.")
        return

    sleep_until(at(9, 45) + timedelta(seconds=20))

    ranges = {}
    for s in pending:
        orb = get_bars(s, at(9, 30), at(9, 45))
        if orb.empty:
            print(f"{s}: no opening range data")
            continue
        ranges[s] = (float(orb.high.max()), float(orb.low.min()))
        print(f"{s}: ORB high {ranges[s][0]}, low {ranges[s][1]}")

    while ranges and now_ny() < at(11, 0):
        for s in list(ranges):
            bars = get_bars(s, at(9, 45), now_ny())
            if len(bars) < 5:
                continue
            setup = find_setup(bars, *ranges[s])
            if setup:
                place_trade(s, setup)
                del ranges[s]
        time.sleep(30)

    for s in ranges:
        log(s, "no_setup", note="no valid setup by 11:00")

    # Do not cancel account-wide orders or close account-wide positions here.
    # Entry orders use DAY time-in-force, and bracket orders carry their own
    # stop-loss/take-profit exits. Leave those protections intact; flattening
    # positions should be an explicit, separately scoped action.
    print("ORB scan finished; leaving orders and positions unchanged.")
    upload_log()


if __name__ == "__main__":
    sys.exit(main())
