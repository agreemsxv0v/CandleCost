"""Candle reading (pipeline stage 5).

A pattern is reported only if it passes the noise filters. A tiny candle in a sleepy market is not a signal, so:
  * the candle must be big enough compared with recent volatility (ATR),
  * reversal patterns must appear after a move in the opposite direction (the context),
  * volume is checked and shown, and weak volume lowers the strength score.
Everything is computed from the daily candles we already store, so it works for any stock.
"""
from dataclasses import dataclass, asdict

import pandas as pd

MIN_BARS = 30
MIN_RANGE_ATR = 0.5     # a candle smaller than half the average daily range is treated as noise
TREND_BARS = 5          # how many bars before the pattern define "what came before"
TREND_MIN_PCT = 1.5     # the earlier move must be at least this large to count as a trend


@dataclass
class Pattern:
    name: str
    bias: str            # bullish | bearish | neutral
    date: str
    strength: int        # 0-100, higher is more convincing
    note: str            # one plain sentence
    volume_ratio: float | None


def _atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    pc = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=n).mean()


def _prior_move(c: pd.Series, i: int) -> float:
    """% move over the TREND_BARS bars before bar i (not including i)."""
    if i - TREND_BARS < 0:
        return 0.0
    return float(c.iloc[i - 1] / c.iloc[i - TREND_BARS - 1] - 1) * 100 if i - TREND_BARS - 1 >= 0 else 0.0


def _score(base: int, vol: float | None, big: float) -> int:
    s = base
    if vol is not None:
        s += 15 if vol >= 1.5 else 5 if vol >= 1.0 else -15
    s += 10 if big >= 1.2 else 0
    return max(0, min(100, s))


def scan_bar(df: pd.DataFrame, i: int, atr: pd.Series, volavg: pd.Series) -> list[Pattern]:
    """Patterns that finish on bar i. Uses only bars up to and including i."""
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = atr.iloc[i]
    if pd.isna(a) or a <= 0 or i < 3:
        return []
    rng = h[i] - l[i]
    body = abs(c[i] - o[i])
    if rng <= 0 or rng < MIN_RANGE_ATR * a:
        return []                                    # noise filter: too small to matter
    big = rng / a
    vol = float(df["volume"].iloc[i] / volavg.iloc[i]) if volavg.iloc[i] and not pd.isna(volavg.iloc[i]) else None
    vr = round(vol, 2) if vol is not None else None
    move = _prior_move(df["close"], i)
    down, up = move <= -TREND_MIN_PCT, move >= TREND_MIN_PCT
    upper, lower = h[i] - max(o[i], c[i]), min(o[i], c[i]) - l[i]
    when = str(df["date"].iloc[i])
    out: list[Pattern] = []

    def add(name, bias, base, note):
        out.append(Pattern(name, bias, when, _score(base, vol, big), note, vr))

    # Hammer: small body at the top, long lower shadow, after a fall.
    if down and body <= 0.35 * rng and lower >= 2 * max(body, 0.05 * rng) and upper <= 0.15 * rng:
        add("Hammer", "bullish", 55, "Sellers pushed price down but buyers took it back by the close, after a fall.")
    # Shooting star: mirror image after a rise.
    if up and body <= 0.35 * rng and upper >= 2 * max(body, 0.05 * rng) and lower <= 0.15 * rng:
        add("Shooting star", "bearish", 55, "Buyers pushed price up but sellers took it back by the close, after a rise.")
    # Engulfing: today's body covers yesterday's body, opposite colour.
    pb = abs(c[i - 1] - o[i - 1])
    if pb > 0 and body > pb:
        if down and c[i - 1] < o[i - 1] and c[i] > o[i] and c[i] >= o[i - 1] and o[i] <= c[i - 1]:
            add("Bullish engulfing", "bullish", 60, "A strong up day fully covered the previous down day, after a fall.")
        if up and c[i - 1] > o[i - 1] and c[i] < o[i] and c[i] <= o[i - 1] and o[i] >= c[i - 1]:
            add("Bearish engulfing", "bearish", 60, "A strong down day fully covered the previous up day, after a rise.")
    # Morning / evening star: big candle, small candle, big candle the other way closing past the middle.
    r1, b1 = h[i - 2] - l[i - 2], abs(c[i - 2] - o[i - 2])
    b2 = abs(c[i - 1] - o[i - 1])
    if r1 >= 0.8 * a and b1 >= 0.6 * r1 and b2 <= 0.3 * b1 and body >= 0.5 * b1:
        mid = (o[i - 2] + c[i - 2]) / 2
        if _prior_move(df["close"], i - 1) <= -TREND_MIN_PCT and c[i - 2] < o[i - 2] and c[i] > o[i] and c[i] > mid:
            add("Morning star", "bullish", 70, "Down day, a pause, then an up day that won back more than half of the fall.")
        if _prior_move(df["close"], i - 1) >= TREND_MIN_PCT and c[i - 2] > o[i - 2] and c[i] < o[i] and c[i] < mid:
            add("Evening star", "bearish", 70, "Up day, a pause, then a down day that gave back more than half of the rise.")
    # Marubozu: almost no shadows, a decisive day.
    if body >= 0.85 * rng and big >= 1.0:
        add("Strong up day" if c[i] > o[i] else "Strong down day", "bullish" if c[i] > o[i] else "bearish", 45,
            "The day opened near one end and closed near the other, with little hesitation.")
    # Inside bar: whole day inside yesterday's range, a squeeze that often comes before a bigger move.
    if h[i] < h[i - 1] and l[i] > l[i - 1] and (h[i - 1] - l[i - 1]) >= 0.8 * a:
        out.append(Pattern("Inside bar", "neutral", when, _score(40, vol, big), "The market paused inside yesterday's range. A move out of it can set the direction.", vr))
    # Doji: open and close almost equal, after a trend.
    if body <= 0.1 * rng and (up or down) and not any(p.name in ("Hammer", "Shooting star") for p in out):
        out.append(Pattern("Doji", "neutral", when, _score(40, vol, big), "Buyers and sellers ended level, which can mean the recent move is tiring.", vr))
    return out


def detect(df: pd.DataFrame, lookback: int = 1) -> list[dict]:
    """Patterns on the last `lookback` bars, strongest first. Empty if there is not enough history."""
    if len(df) < MIN_BARS:
        return []
    atr = _atr(df)
    volavg = df["volume"].shift(1).rolling(20, min_periods=10).mean()
    found: list[Pattern] = []
    for i in range(max(3, len(df) - lookback), len(df)):
        found += scan_bar(df, i, atr, volavg)
    found.sort(key=lambda p: (p.date, p.strength), reverse=True)
    return [asdict(p) for p in found]
