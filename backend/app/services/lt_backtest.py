"""Replay the long-term weekly rule over history. Honest rules of the test:

  * The rule is exactly longterm.add_trend's CANDIDATE: Advancing (price above a rising 30-week average), ahead of the Nifty 50 over
    26 weeks, within 25% of its 52-week high, up over 52 weeks. Every number looks backwards only.
  * The signal is seen at Friday's weekly close, the entry is the NEXT week's first open (no look-ahead). A signal counts only when the
    stock was not a candidate the week before (a new signal), and a stock is not entered again while a trade of it is still running.
  * Two ways of leaving are tested:
      A. hold exactly 26 weeks (a fixed holding period).
      B. hold while the trend lasts: leave at the next open after a weekly close below the 30-week average, or after a 25% fall from the
         entry price (the review trigger). Trades still open at the end of the data are left out, not marked.
  * Both are compared with the Nifty 50 over the SAME dates (excess = stock return minus Nifty return) and with benchmarks:
    any stock entered on any week (sampled without overlap), and any Advancing stock that was not a fresh signal.
  * Round-trip charges (0.27%) are subtracted from every stock trade.
Caveats that cannot be removed: the 50 stocks are TODAY'S Nifty 50, so stocks that dropped out of the index are missing (survivorship
bias flatters everything); signals cluster in rising markets, so many trades share the same months and are not independent.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.config import get_settings
from app.services import longterm

HORIZON = 26
STOP_PCT = 25.0


def _stats(trades: list[dict]) -> dict:
    if not trades:
        return {"n": 0}
    r = np.array([t["ret"] for t in trades]); x = np.array([t["excess"] for t in trades]); nf = np.array([t["nifty"] for t in trades])
    out = {"n": len(trades), "avg_ret": round(float(r.mean()), 1), "median_ret": round(float(np.median(r)), 1), "avg_nifty": round(float(nf.mean()), 1),
           "avg_excess": round(float(x.mean()), 1), "median_excess": round(float(np.median(x)), 1), "beat_nifty_pct": round(100 * float((x > 0).mean())),
           "worst": round(float(r.min()), 1), "best": round(float(r.max()), 1)}
    if "weeks" in trades[0]:
        out["avg_weeks"] = round(float(np.mean([t["weeks"] for t in trades])), 1)
    return out


def _prep(db: Session):
    daily, nifty = longterm.load_daily(db)
    if nifty is None:
        raise ValueError("The Nifty 50 history is missing. The back-test compares every trade with it, so run a price update with the Upstox token set first.")
    frames = {sym: longterm.add_trend(longterm.weekly(df), nifty) for sym, (_, df) in daily.items()}
    return frames, nifty


def run_backtest(db: Session) -> dict:
    cfg = get_settings()
    cost = cfg.charges_pct
    frames, nifty = _prep(db)
    rng = np.random.default_rng(7)
    sig_a, sig_b, adv, anyw = [], [], [], []
    for sym, w in frames.items():
        n = len(w)
        idx = w.index
        cand = w["candidate"].to_numpy(); stage = w["stage"].to_numpy(); close = w["close"].to_numpy(); opn = w["open"].to_numpy()
        ma30 = w["ma30"].to_numpy()
        nclose = nifty["close"].reindex(idx).to_numpy(); nopen = nifty["open"].reindex(idx).to_numpy()
        first_valid = int(np.argmax(~np.isnan(w["slope"].to_numpy()) & ~np.isnan(w["rs26"].to_numpy()) & ~np.isnan(w["ret52"].to_numpy()))) if n else 0

        def trade(i, j, kind):
            """Enter at week i+1's open, leave at week j's close (kind 'close') or week j+1's open (kind 'open')."""
            e = opn[i + 1]; ne = nopen[i + 1]
            x, nx = (close[j], nclose[j]) if kind == "close" else (opn[j + 1], nopen[j + 1])
            if not np.isfinite([e, ne, x, nx]).all() or e <= 0 or ne <= 0:
                return None
            ret = (x / e - 1) * 100 - cost; nret = (nx / ne - 1) * 100
            return {"sym": sym, "date": str(idx[i].date()), "year": int(idx[i].year), "ret": float(ret), "nifty": float(nret), "excess": float(ret - nret)}

        # A and B: fresh signals, one trade per stock at a time
        busy_a = busy_b = -1
        for i in range(max(first_valid, longterm.MIN_WEEKS), n - 1):
            fresh = cand[i] and not cand[i - 1]
            if fresh and i > busy_a and i + HORIZON < n:
                t = trade(i, i + HORIZON, "close")
                if t:
                    sig_a.append(t); busy_a = i + HORIZON
            if fresh and i > busy_b:
                j = None
                for k in range(i + 1, n - 1):
                    if close[k] < ma30[k] or close[k] <= opn[i + 1] * (1 - STOP_PCT / 100):
                        j = k; break
                if j is not None:
                    t = trade(i, j, "open")
                    if t:
                        t["weeks"] = j + 1 - (i + 1); sig_b.append(t); busy_b = j
                else:
                    busy_b = n                                          # still open at the end of the data: left out
        # benchmarks (26-week trades): any Advancing week that was not a fresh signal, and any week at all
        last_adv = last_any = -1
        for i in range(longterm.MIN_WEEKS, n - HORIZON - 1):
            if stage[i] == 2 and not (cand[i] and not cand[i - 1]) and i > last_adv and rng.random() < 0.5:
                t = trade(i, i + HORIZON, "close")
                if t:
                    adv.append(t); last_adv = i + HORIZON
            if i > last_any and rng.random() < 0.3:
                t = trade(i, i + HORIZON, "close")
                if t:
                    anyw.append(t); last_any = i + HORIZON

    def by_year(ts):
        ys = {}
        for t in ts:
            ys.setdefault(str(t["year"]), []).append(t)
        return {y: _stats(v) for y, v in sorted(ys.items())}

    a_sorted = sorted(sig_a, key=lambda t: t["date"])
    half = len(a_sorted) // 2
    res = {
        "rule": "New long-term candidate: Advancing, ahead of the Nifty 50 over 26 weeks, within 25% of the 52-week high, up over 52 weeks",
        "period": {"first": min((t["date"] for t in sig_a), default=None), "last": max((t["date"] for t in sig_a), default=None)},
        "stocks": len(frames),
        "hold_26_weeks": _stats(a_sorted), "hold_while_trend_lasts": _stats(sig_b),
        "by_year": by_year(a_sorted), "first_half": _stats(a_sorted[:half]), "second_half": _stats(a_sorted[half:]),
        "benchmarks": {"Advancing stock, not a fresh signal": _stats(adv), "Any stock, any week": _stats(anyw)},
        "caveat": "The 50 stocks are today's Nifty 50, so stocks that dropped out of the index are missing. That flatters every number here, including the benchmarks. "
                  "Signals cluster in rising markets, so many trades share the same months and are not independent: treat the averages as rough.",
    }
    res["verdict"] = verdict(res)
    return res


def verdict(r: dict) -> dict:
    a, b = r["hold_26_weeks"], r["benchmarks"]["Any stock, any week"]
    if a.get("n", 0) < 60:
        return {"level": "unclear", "text": f"Only {a.get('n', 0)} trades. Too few to say anything."}
    gap = a["avg_excess"] - b.get("avg_excess", 0)
    halves = r["first_half"].get("avg_excess", 0) > 0 and r["second_half"].get("avg_excess", 0) > 0
    if a["avg_excess"] >= 2 and gap >= 1.5 and a["beat_nifty_pct"] >= 55 and halves:
        return {"level": "edge", "text": f"Candidates beat the Nifty 50 by {a['avg_excess']:+.1f} points on average over 26 weeks, {gap:+.1f} better than any stock, and in both halves of the period. Encouraging, but survivorship bias flatters it. Not proof."}
    if a["avg_excess"] <= 0 or gap < 0.5:
        return {"level": "none", "text": f"No edge over picking any stock. Candidates averaged {a['avg_excess']:+.1f} points against the Nifty 50 over 26 weeks; any stock averaged {b.get('avg_excess', 0):+.1f}."}
    return {"level": "weak", "text": f"A small, unreliable edge: candidates averaged {a['avg_excess']:+.1f} points against the Nifty 50 over 26 weeks ({gap:+.1f} better than any stock), beating it in {a['beat_nifty_pct']}% of trades"
                                   + ("" if halves else ", but not in both halves of the period") + ". Not strong enough to rely on."}


RESULT_PATH = Path("data") / "backtest_longterm.json"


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
