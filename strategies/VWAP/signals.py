"""Pure VWAP signal and risk helpers; no broker or network dependencies."""

def classify_signal(previous_close, close, previous_vwap, current_vwap, deviation_pct):
    """Return buy/sell only when price turns toward VWAP while still stretched."""
    if previous_close < previous_vwap * (1 - deviation_pct) and previous_close < close < current_vwap:
        return "buy"
    if previous_close > previous_vwap * (1 + deviation_pct) and previous_vwap < close < previous_close:
        return "sell"
    return None


def valid_bracket(side, entry, stop, target, min_reward_to_risk=1.0):
    """Ensure stop/target are on the correct sides and reward meets the floor."""
    if side == "buy":
        risk, reward = entry - stop, target - entry
    elif side == "sell":
        risk, reward = stop - entry, entry - target
    else:
        return False
    return risk > 0 and reward > 0 and reward / risk >= min_reward_to_risk
