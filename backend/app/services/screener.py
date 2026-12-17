"""Minervini Trend Template + relative-strength rating, computed from stored daily closes only."""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.services import indicators

# Every threshold lives here so it can become a setting later.
T = {"above_low_pct": 30.0, "within_high_pct": 25.0, "rs_min": 70, "slope_days": 21, "min_bars": 252, "min_peers": 10}
RS_WEIGHTS = ((63, 0.4), (126, 0.2), (189, 0.2), (252, 0.2))  # IBD-style: recent quarter counts double


@dataclass
class Rule:
    id: int
    label: str
    ok: bool
    detail: str


def rs_score(close: pd.Series) -> float | None:
    """Weighted 3/6/9/12-month return. Higher = stronger. None if history is too short."""
    if len(close) <= 252:
        return None
    last = close.iloc[-1]
    return float(sum(w * (last / close.iloc[-1 - n] - 1) for n, w in RS_WEIGHTS))


def rs_ratings(scores: dict[str, float | None]) -> dict[str, int | None]:
    """Percentile rank 1-99 within the peer group (a stock is only ranked against its own market)."""
    valid = {k: v for k, v in scores.items() if v is not None}
    if not valid:
        return {k: None for k in scores}
    ranks = pd.Series(valid).rank(pct=True, method="average")
    out = {k: int(min(99, max(1, round(float(r) * 99)))) for k, r in ranks.items()}
    return {k: out.get(k) for k in scores}


def trend_template(df: pd.DataFrame, rs: int | None) -> list[Rule] | None:
    """df: date, open, high, low, close, volume (oldest first). None when there is not enough history."""
    if len(df) < T["min_bars"]:
        return None
    ind = indicators.compute(df)
    last, prev = ind.iloc[-1], ind.iloc[-1 - T["slope_days"]]
    px = last["close"]
    hi52, lo52 = ind["high"].tail(252).max(), ind["low"].tail(252).min()
    above_low = (px / lo52 - 1) * 100
    below_high = (1 - px / hi52) * 100
    s50, s150, s200 = last["sma50"], last["sma150"], last["sma200"]
    rules = [
        Rule(1, "Price above 150-day and 200-day averages", px > s150 and px > s200, f"{px:.2f} vs {s150:.2f} / {s200:.2f}"),
        Rule(2, "150-day average above 200-day average", s150 > s200, f"{s150:.2f} vs {s200:.2f}"),
        Rule(3, "200-day average rising for 1 month", s200 > prev["sma200"], f"{s200:.2f} vs {prev['sma200']:.2f} a month ago"),
        Rule(4, "50-day average above 150-day and 200-day", s50 > s150 and s50 > s200, f"{s50:.2f} vs {s150:.2f} / {s200:.2f}"),
        Rule(5, "Price above 50-day average", px > s50, f"{px:.2f} vs {s50:.2f}"),
        Rule(6, f"Price at least {T['above_low_pct']:.0f}% above 52-week low", above_low >= T["above_low_pct"], f"{above_low:.1f}% above {lo52:.2f}"),
        Rule(7, f"Price within {T['within_high_pct']:.0f}% of 52-week high", below_high <= T["within_high_pct"], f"{below_high:.1f}% below {hi52:.2f}"),
        Rule(8, f"Relative strength rating {T['rs_min']} or higher", rs is not None and rs >= T["rs_min"], "not ranked" if rs is None else f"RS {rs}"),
    ]
    for r in rules:
        r.ok = bool(r.ok)  # numpy bools are not JSON-serialisable
    return rules


def verdict(rules: list[Rule]) -> str:
    met = sum(r.ok for r in rules)
    return "Pass" if met == len(rules) else "Watch" if met >= len(rules) - 1 else "Fail"
