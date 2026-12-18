"""Buy setups: where the trend rules, the candle reading and the risk card agree.

A stock only gets a setup if it first PASSES all 8 Trend Template rules (the trend is the gate). Then one of two entries:

  Pullback  : a short dip back toward the 20-day average inside the uptrend, followed by a bullish candle
              (hammer, bullish engulfing or morning star) in the last 3 days.
  Breakout  : today closes above the highest high of the previous 20 days, on clearly higher volume,
              while still close to the 52-week high.

These are rules of thumb from the proposal, not predictions. No setup is a valid answer for most days.
"""
import pandas as pd

BULLISH_REVERSALS = {"Hammer", "Bullish engulfing", "Morning star"}
PULLBACK_MIN_DIP = 3.0        # % below the recent 10-day closing high
SMA20_BAND = (-3.0, 4.0)      # % distance of the close from the 20-day average
BREAKOUT_VOL = 1.4            # times the 20-day average volume
NEAR_HIGH = 3.0               # % below the 52-week high


def detect_setup(df: pd.DataFrame, verdict: str, candles: list[dict]) -> dict | None:
    if verdict != "Pass" or len(df) < 60:
        return None
    c, h, v = df["close"], df["high"], df["volume"].astype(float)
    last = float(c.iloc[-1])
    sma20 = float(c.tail(20).mean())
    dist20 = (last / sma20 - 1) * 100
    dip = (1 - last / float(c.tail(10).max())) * 100
    vol_ratio = float(v.iloc[-1] / v.iloc[-21:-1].mean()) if v.iloc[-21:-1].mean() > 0 else None
    high_252 = float(h.tail(252).max())
    below_high = (1 - last / high_252) * 100

    # Breakout: strongest, most specific, so it is checked first.
    if float(c.iloc[-1]) > float(h.iloc[-21:-1].max()) and vol_ratio and vol_ratio >= BREAKOUT_VOL and below_high <= NEAR_HIGH:
        return {"type": "Breakout", "label": "Breakout on volume", "candle": None,
                "why": [f"Closed above the highest high of the last 20 days", f"Volume {vol_ratio:.1f}x the 20-day average",
                        f"Only {below_high:.1f}% below the 52-week high"]}

    bull = [p for p in candles if p["name"] in BULLISH_REVERSALS]
    if bull and dip >= PULLBACK_MIN_DIP and SMA20_BAND[0] <= dist20 <= SMA20_BAND[1]:
        p = max(bull, key=lambda x: x["strength"])
        return {"type": "Pullback", "label": f"Pullback + {p['name']}", "candle": p["name"],
                "why": [f"Dipped {dip:.1f}% from its 10-day closing high, now {dist20:+.1f}% from the 20-day average",
                        f"{p['name']} on {p['date']}: {p['note']}", "Still passes all 8 trend rules"]}
    return None
