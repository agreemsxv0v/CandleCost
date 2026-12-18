"""Replay the buy-setup rules over history to see how they would have done. Honest rules of the test:

  * Same logic as the live app: the Trend Template gate (8 rules, RS ranked per day), then candles.detect and setups.detect_setup
    on data up to the signal day only.
  * The signal is seen at the close, the entry is the NEXT day's open (no look-ahead).
  * Exit: stop 2 x ATR below entry, target 2R above (the risk card's numbers), or after 20 trading days at the close.
    If a day touches both stop and target, the stop is assumed to hit first. Gaps through a level exit at the open.
  * Round-trip charges (0.27%) are subtracted. Results are in R (multiples of the amount risked).
  * One trade per stock at a time.
Caveat that cannot be removed: the 50 stocks are TODAY'S Nifty 50, so stocks that fell out of the index are missing (survivorship bias).
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import PriceDaily, Stock
from app.services import candles, indicators, screener, setups

MAX_HOLD = 20
WINDOW = 300          # bars of history handed to the candle and setup readers (they only need the last ~260)


def load_frames(db: Session) -> dict[str, pd.DataFrame]:
    out = {}
    for s in db.scalars(select(Stock).where(Stock.in_watchlist.is_(True), Stock.exchange.in_(["NSE", "BSE"])).order_by(Stock.symbol)).all():
        rows = db.execute(select(PriceDaily.date, PriceDaily.open, PriceDaily.high, PriceDaily.low, PriceDaily.close, PriceDaily.volume)
                          .where(PriceDaily.stock_id == s.id).order_by(PriceDaily.date)).all()
        out[s.symbol] = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close", "volume"])
    return out


def trend_pass_flags(frames: dict[str, pd.DataFrame]) -> dict[str, pd.Series]:
    """For every stock and day: does it pass all 8 Trend Template rules? Same rules as screener.trend_template, computed for all days at once."""
    scores = {}
    for sym, df in frames.items():
        c = df["close"]
        scores[sym] = sum(w * (c / c.shift(n) - 1) for n, w in screener.RS_WEIGHTS).set_axis(df["date"])
    sc = pd.DataFrame(scores)
    rating = (sc.rank(axis=1, pct=True, method="average") * 99).round().clip(1, 99)      # 1-99 percentile per day, like rs_ratings
    flags = {}
    for sym, df in frames.items():
        ind = indicators.compute(df)
        c = ind["close"]
        lo52, hi52 = ind["low"].rolling(252).min(), ind["high"].rolling(252).max()
        rs = rating[sym].reindex(df["date"]).to_numpy()
        ok = ((c > ind["sma150"]) & (c > ind["sma200"]) & (ind["sma150"] > ind["sma200"]) & (ind["sma200"] > ind["sma200"].shift(21))
              & (ind["sma50"] > ind["sma150"]) & (ind["sma50"] > ind["sma200"]) & (c > ind["sma50"])
              & ((c / lo52 - 1) * 100 >= screener.T["above_low_pct"]) & ((1 - c / hi52) * 100 <= screener.T["within_high_pct"])
              & (rs >= screener.T["rs_min"]))
        ok = ok.fillna(False)
        ok.iloc[: screener.T["min_bars"] - 1] = False                       # not enough history yet, as in the live screener
        flags[sym] = ok
    return flags


def walk(df: pd.DataFrame, j: int, entry: float, stop: float, target: float) -> tuple[float, str, int] | None:
    """Follow a trade entered at the open of bar j. Returns (exit price, reason, exit bar) or None while it is still open.
    A day that touches both levels counts as a stop. A gap through a level exits at that day's open."""
    end = j + MAX_HOLD - 1
    for k in range(j, min(end, len(df) - 1) + 1):
        o, h, l = float(df["open"].iloc[k]), float(df["high"].iloc[k]), float(df["low"].iloc[k])
        if k > j and o <= stop:
            return o, "stop", k
        if l <= stop:
            return stop, "stop", k
        if k > j and o >= target:
            return o, "target", k
        if h >= target:
            return target, "target", k
    if end > len(df) - 1:
        return None                                               # still open: not enough days yet
    return float(df["close"].iloc[end]), "time", end


def trade_r(entry: float, exit_px: float, risk: float, charges_pct: float) -> float:
    return (exit_px - entry) / risk - charges_pct / 100 * entry / risk


def simulate(df: pd.DataFrame, i: int, atr_i: float, cfg) -> dict | None:
    """Trade signalled at the close of bar i. None if the trade is not fully resolved yet or cannot be formed."""
    j = i + 1
    if j >= len(df) or not np.isfinite(atr_i) or atr_i <= 0:
        return None
    entry = float(df["open"].iloc[j])
    risk = atr_i * cfg.atr_stop_multiple
    res = walk(df, j, entry, entry - risk, entry + risk * cfg.reward_risk)
    if res is None:
        return None
    exit_px, reason, k_exit = res
    return {"r": trade_r(entry, exit_px, risk, cfg.charges_pct), "reason": reason, "days": k_exit - j + 1, "entry_date": df["date"].iloc[j],
            "exit_idx": k_exit, "ret_pct": (exit_px / entry - 1) * 100}


def stats(trades: list[dict]) -> dict:
    if not trades:
        return {"n": 0}
    r = np.array([t["r"] for t in trades])
    wins, losses = r[r > 0], r[r <= 0]
    why = pd.Series([t["reason"] for t in trades]).value_counts(normalize=True)
    return {"n": len(r), "win_rate": round(float((r > 0).mean()), 3), "avg_r": round(float(r.mean()), 3), "median_r": round(float(np.median(r)), 3),
            "profit_factor": round(float(wins.sum() / abs(losses.sum())), 2) if losses.sum() < 0 else None,
            "target_pct": round(float(why.get("target", 0)), 3), "stop_pct": round(float(why.get("stop", 0)), 3), "time_pct": round(float(why.get("time", 0)), 3),
            "avg_days": round(float(np.mean([t["days"] for t in trades])), 1), "avg_ret_pct": round(float(np.mean([t["ret_pct"] for t in trades])), 2)}


def verdict(res: dict) -> str:
    s = res["setups"]
    if s.get("n", 0) < 100:
        return "Too few past setups to judge."
    best = max((b.get("avg_r", -9) for b in res["benchmarks"].values()), default=0)
    if s["avg_r"] >= 0.15 and s["avg_r"] - best >= 0.1:
        return "The setups beat random entries on past data. Still unproven on future trades."
    if s["avg_r"] > 0.05:
        return "Slightly positive, but not clearly better than entering at random. Treat as a checklist, not an edge."
    return "No edge over random entries on past data. Use the setups as a checklist only."


def run_backtest(db: Session, frames: dict[str, pd.DataFrame] | None = None, seed: int = 11) -> dict:
    cfg = get_settings()
    frames = frames or load_frames(db)
    flags = trend_pass_flags(frames)
    setup_trades, nosetup_trades, any_trades = [], [], []
    rng = np.random.default_rng(seed)
    for sym, df in frames.items():
        atr = indicators.atr(df).to_numpy()
        passes = np.flatnonzero(flags[sym].to_numpy())
        free_s = free_n = -1                                       # first bar index each series may trade again
        for i in passes:
            has_setup = None
            if i >= free_s or i >= free_n:
                w = df.iloc[max(0, i - WINDOW + 1): i + 1]
                has_setup = setups.detect_setup(w, "Pass", candles.detect(w, lookback=3))
            if has_setup and i >= free_s:
                t = simulate(df, i, float(atr[i]), cfg)
                if t:
                    t.update(symbol=sym, kind=has_setup["type"]); setup_trades.append(t); free_s = t["exit_idx"] + 1
            elif not has_setup and i >= free_n:
                t = simulate(df, i, float(atr[i]), cfg)
                if t:
                    t.update(symbol=sym, kind="Pass, no setup"); nosetup_trades.append(t); free_n = t["exit_idx"] + 1
        for i in rng.choice(np.arange(260, len(df) - MAX_HOLD - 1), size=min(80, max(0, len(df) - 300)), replace=False) if len(df) > 320 else []:
            t = simulate(df, int(i), float(atr[i]), cfg)
            if t:
                t.update(symbol=sym, kind="Any day"); any_trades.append(t)
    setup_trades.sort(key=lambda t: t["entry_date"])
    years = {}
    for t in setup_trades:
        years.setdefault(str(t["entry_date"])[:4], []).append(t)
    half = len(setup_trades) // 2
    res = {
        "rules": {"stop_atr": cfg.atr_stop_multiple, "reward_risk": cfg.reward_risk, "max_hold_days": MAX_HOLD, "charges_pct": cfg.charges_pct, "entry": "next day's open"},
        "span": {"from": str(setup_trades[0]["entry_date"]) if setup_trades else None, "to": str(setup_trades[-1]["entry_date"]) if setup_trades else None, "stocks": len(frames)},
        "setups": stats(setup_trades),
        "by_type": {k: stats([t for t in setup_trades if t["kind"] == k]) for k in ("Pullback", "Breakout")},
        "by_year": {y: stats(v) for y, v in sorted(years.items())},
        "first_half": stats(setup_trades[:half]), "second_half": stats(setup_trades[half:]),
        "benchmarks": {"Trend Template pass, no setup": stats(nosetup_trades), "Any stock, any day (random sample)": stats(any_trades)},
        "caveat": "The 50 stocks are today's Nifty 50, so stocks that dropped out of the index are missing. That flatters every number here, including the benchmarks.",
    }
    res["verdict"] = verdict(res)
    return res


RESULT_PATH = Path("data") / "backtest_setups.json"


def load_result() -> dict | None:
    try:
        return json.loads(RESULT_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def run_and_save(db: Session) -> dict:
    res = run_backtest(db)
    res["ran_at"] = datetime.now(timezone.utc).isoformat()
    RESULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULT_PATH.write_text(json.dumps(res, default=str), encoding="utf-8")
    return res
