"""Risk maths: where to get out, how many shares, what it can cost. Pure arithmetic, no prediction."""
import math

import pandas as pd

from app.services import indicators


def size_position(entry: float, stop: float, capital: float, risk_pct: float, max_position_pct: float, reward_risk: float, charges_pct: float,
                  target: float | None = None) -> dict | None:
    """Shares are limited by BOTH the per-trade risk and the position-size cap; the tighter one wins."""
    per_share = entry - stop
    if not all(math.isfinite(x) for x in (entry, stop)) or entry <= 0 or stop <= 0 or per_share <= 0:
        return None
    shares = max(0, min(math.floor(capital * risk_pct / 100 / per_share), math.floor(capital * max_position_pct / 100 / entry)))
    value = shares * entry
    charges = value * charges_pct / 100
    max_loss = shares * per_share + charges
    tgt = target if target is not None else entry + per_share * reward_risk
    return {
        "entry": round(entry, 2), "stop": round(stop, 2), "target": round(tgt, 2), "shares": shares,
        "position_value": round(value), "position_pct": round(100 * value / capital, 1), "max_loss": round(max_loss),
        "max_loss_pct": round(100 * max_loss / capital, 2), "rr": round((tgt - entry) / per_share, 2), "charges": round(charges),
        "affordable": shares > 0, "stop_pct": round(100 * per_share / entry, 2),
    }


def risk_card(df: pd.DataFrame, capital: float, risk_pct: float, max_position_pct: float, atr_mult: float, reward_risk: float, charges_pct: float) -> dict | None:
    """df: date, open, high, low, close, volume (oldest first). Entry is the latest close (a reference, not a promise of fill)."""
    if len(df) < 15:
        return None
    atr = float(indicators.atr(df).iloc[-1])
    entry = float(df["close"].iloc[-1])
    card = size_position(entry, entry - atr * atr_mult, capital, risk_pct, max_position_pct, reward_risk, charges_pct)
    return None if card is None else {**card, "atr": round(atr, 2)}
