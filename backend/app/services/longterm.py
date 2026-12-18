"""The long-term weekly track: where is each stock in its multi-month cycle, and is the business behind it sound?

Trend (the core, and the only part that is back-tested): weekly candles and the 30-week average (the classic stage analysis).
  Advancing  = price above a rising 30-week average         Topping   = price above a flat or falling one
  Declining  = price below a falling 30-week average         Basing    = price below a flat or rising one
A long-term CANDIDATE is Advancing, beating the Nifty 50 over 26 weeks, within 25% of its 52-week high and up over 52 weeks.
Business flags (from Yahoo's free summary numbers: valuation, returns, debt, growth) never change the stage or the candidate list.
They are rough, can be stale or distorted (a merger can double reported growth), and must be checked against the company's own results.
Never a prediction, and never a daily signal: this is meant to be looked at once a week.
"""
import json
import logging
import time as _time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import PriceDaily, Stock

log = logging.getLogger("candlecast.longterm")
FUND_FILE = Path("data") / "fundamentals.json"
FUND_DAYS = 7
MIN_WEEKS = 60                  # about 14 months of history before a stage is meaningful (30-week average + 26-week return + slope)
SLOPE_WEEKS = 4
STAGES = {1: "Basing", 2: "Advancing", 3: "Topping", 4: "Declining"}
RULES = {"max_position_pct": 10, "max_sector_pct": 30, "tranches": 3, "review_drawdown_pct": 25, "min_holding_years": 5}


# ---------- weekly data ----------
def weekly(df: pd.DataFrame) -> pd.DataFrame:
    """Daily candles to weekly candles (weeks end on Friday). The newest week may still be in progress."""
    d = df.copy()
    d.index = pd.to_datetime(d["date"])
    w = d.resample("W-FRI").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    return w.dropna(subset=["close"])


def add_trend(w: pd.DataFrame, nifty: pd.DataFrame | None) -> pd.DataFrame:
    """Columns used by the stage rules. Everything looks backwards only, so each row could have been computed on its own day."""
    w = w.copy()
    c = w["close"]
    w["ma10"], w["ma30"] = c.rolling(10).mean(), c.rolling(30).mean()
    w["slope"] = (w["ma30"] / w["ma30"].shift(SLOPE_WEEKS) - 1) * 100
    w["hi52"] = w["high"].rolling(52).max()
    w["ret26"], w["ret52"] = (c / c.shift(26) - 1) * 100, (c / c.shift(52) - 1) * 100
    if nifty is not None and len(nifty):
        n26 = ((nifty["close"] / nifty["close"].shift(26) - 1) * 100).reindex(w.index)
        w["rs26"] = w["ret26"] - n26
    else:
        w["rs26"] = np.nan
    w["from_high"] = (1 - c / w["hi52"]) * 100
    up = (c > w["ma30"])
    rising = w["slope"] > 0
    w["stage"] = np.where(up & rising, 2, np.where(up & ~rising, 3, np.where(~up & ~rising, 4, 1)))
    w.loc[w["ma30"].isna() | w["slope"].isna(), "stage"] = 0
    w["candidate"] = (w["stage"] == 2) & (w["rs26"] > 0) & (w["from_high"] <= 25) & (w["ret52"] > 0)
    return w


def _stage_weeks(stage: pd.Series) -> int:
    s = stage.to_numpy()
    n = 0
    for v in s[::-1]:
        if v != s[-1]:
            break
        n += 1
    return n


def load_daily(db: Session) -> tuple[dict[str, tuple[Stock, pd.DataFrame]], pd.DataFrame | None]:
    """Daily candles for every Indian watchlist stock, plus the Nifty 50 as weekly candles (None if the index was never downloaded)."""
    out = {}
    for s in db.scalars(select(Stock).where(Stock.in_watchlist.is_(True), Stock.exchange.in_(["NSE", "BSE"])).order_by(Stock.symbol)).all():
        rows = db.execute(select(PriceDaily.date, PriceDaily.open, PriceDaily.high, PriceDaily.low, PriceDaily.close, PriceDaily.volume)
                          .where(PriceDaily.stock_id == s.id).order_by(PriceDaily.date)).all()
        if rows:
            out[s.symbol] = (s, pd.DataFrame(rows, columns=["date", "open", "high", "low", "close", "volume"]))
    ix = db.scalar(select(Stock).where(Stock.symbol == "NIFTY50", Stock.exchange == "INDEX"))
    nifty = None
    if ix:
        rows = db.execute(select(PriceDaily.date, PriceDaily.open, PriceDaily.high, PriceDaily.low, PriceDaily.close, PriceDaily.volume)
                          .where(PriceDaily.stock_id == ix.id).order_by(PriceDaily.date)).all()
        if rows:
            nifty = weekly(pd.DataFrame(rows, columns=["date", "open", "high", "low", "close", "volume"]))
    return out, nifty


def _round(x, d=1):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), d)


def stock_row(stock: Stock, df: pd.DataFrame, nifty: pd.DataFrame | None, fund: dict | None = None) -> dict | None:
    w = add_trend(weekly(df), nifty)
    if len(w) < MIN_WEEKS or w["stage"].iloc[-1] == 0:
        return None
    last = w.iloc[-1]
    st = int(last["stage"])
    why = []
    if last["stage"] == 2:
        why.append("price is above a rising 30-week average")
    if last["rs26"] > 0:
        why.append(f"ahead of the Nifty 50 by {last['rs26']:.0f} points over 26 weeks")
    if last["from_high"] <= 25:
        why.append(f"within {last['from_high']:.0f}% of its 52-week high")
    row = {"symbol": stock.symbol, "name": stock.name, "sector": stock.sector, "price": _round(last["close"], 2), "as_of": str(df["date"].iloc[-1]),
           "stage": st, "stage_name": STAGES[st], "weeks_in_stage": _stage_weeks(w["stage"]), "candidate": bool(last["candidate"]),
           "ma10": _round(last["ma10"], 2), "ma30": _round(last["ma30"], 2), "slope_pct": _round(last["slope"], 2), "ret26": _round(last["ret26"]),
           "ret52": _round(last["ret52"]), "rs26": _round(last["rs26"]), "from_high_pct": _round(last["from_high"]), "why": why if last["candidate"] else [],
           "review_below": _round(last["ma30"], 2)}
    f = fund or {}
    row["fund"] = {k: f.get(k) for k in ("pe", "fwd_pe", "roe", "debt_equity", "rev_growth", "earn_growth", "margin")} if f else None
    row["flags"] = business_flags(f, stock.sector) if f else []
    row["direction"] = direction(f) if f else None
    return row


def analyze(db: Session) -> dict:
    daily, nifty = load_daily(db)
    funds = load_fundamentals()
    rows = [r for sym, (s, df) in daily.items() if (r := stock_row(s, df, nifty, funds.get("items", {}).get(sym)))]
    nrow = None
    if nifty is not None:
        nw = add_trend(nifty, None)
        if len(nw) >= MIN_WEEKS:
            l = nw.iloc[-1]
            nrow = {"stage_name": STAGES.get(int(l["stage"]), "–"), "ret26": _round(l["ret26"]), "ret52": _round(l["ret52"])}
    counts = {STAGES[k]: sum(r["stage"] == k for r in rows) for k in STAGES}
    as_of = max((r["as_of"] for r in rows), default=None)
    rows.sort(key=lambda r: (not r["candidate"], r["stage"] != 2, -(r["rs26"] if r["rs26"] is not None else -999)))
    return {"as_of": as_of, "nifty": nrow, "counts": counts, "candidates": sum(r["candidate"] for r in rows), "rows": rows,
            "fundamentals_as_of": funds.get("fetched_at"), "rules": RULES}


def series(db: Session, symbol: str, weeks: int = 104) -> list[dict] | None:
    daily, nifty = load_daily(db)
    if symbol not in daily:
        return None
    w = add_trend(weekly(daily[symbol][1]), nifty).tail(weeks)
    return [{"date": str(i.date()), "close": _round(r["close"], 2), "ma10": _round(r["ma10"], 2), "ma30": _round(r["ma30"], 2)} for i, r in w.iterrows()]


# ---------- business flags (rough, from Yahoo's free summary numbers) ----------
def fetch_fundamentals(yf_symbol: str) -> dict:
    import yfinance as yf
    i = yf.Ticker(yf_symbol).info
    pick = lambda k: (float(i[k]) if isinstance(i.get(k), (int, float)) and not isinstance(i.get(k), bool) else None)    # noqa: E731
    return {"pe": pick("trailingPE"), "fwd_pe": pick("forwardPE"), "roe": pick("returnOnEquity"), "debt_equity": pick("debtToEquity"),
            "rev_growth": pick("revenueGrowth"), "earn_growth": pick("earningsGrowth"), "margin": pick("profitMargins"), "sector": i.get("sector")}


def _financial(sector: str | None) -> bool:
    return bool(sector) and ("financ" in sector.lower() or "bank" in sector.lower())


def business_flags(f: dict, sector: str | None = None) -> list[str]:
    """Plain red flags. Banks and lenders are not judged on debt (their business is borrowing)."""
    out = []
    sector = sector or f.get("sector")
    fin = _financial(sector)
    pe = f.get("pe") or f.get("fwd_pe")
    if f.get("pe") is not None and f["pe"] > 50:
        out.append(f"Expensive: P/E {f['pe']:.0f}")
    if f.get("roe") is not None and f["roe"] < 0.10 and not fin:
        out.append(f"Low return on equity ({f['roe'] * 100:.0f}%)")
    if f.get("debt_equity") is not None and f["debt_equity"] > 150 and not fin:
        out.append(f"High debt (debt/equity {f['debt_equity']:.0f}%)")
    if f.get("earn_growth") is not None and f["earn_growth"] < -0.10:
        out.append(f"Earnings falling ({f['earn_growth'] * 100:.0f}%)")
    if f.get("rev_growth") is not None and f["rev_growth"] < 0:
        out.append(f"Sales shrinking ({f['rev_growth'] * 100:.0f}%)")
    if pe is None and f.get("margin") is not None and f["margin"] < 0:
        out.append("Loss-making")
    return out


def direction(f: dict) -> str | None:
    """Is the business improving? From reported earnings and sales growth only."""
    e, r = f.get("earn_growth"), f.get("rev_growth")
    if e is None and r is None:
        return None
    if (e is not None and e < -0.10) or (r is not None and r < 0):
        return "Weakening"
    if (e is not None and e > 0.10) and (r is None or r > 0.05):
        return "Improving"
    return "Steady"


def load_fundamentals() -> dict:
    try:
        return json.loads(FUND_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def fundamentals_due(now: datetime | None = None) -> bool:
    d = load_fundamentals()
    if not d.get("fetched_at"):
        return True
    return (now or datetime.now(timezone.utc)) - datetime.fromisoformat(d["fetched_at"]) > timedelta(days=FUND_DAYS)


def refresh_fundamentals(db: Session, fetch=fetch_fundamentals, pause: float = 0.3) -> dict:
    """Yahoo summary numbers for every Indian watchlist stock. One failing stock never stops the others; three in a row stops the run."""
    old = load_fundamentals().get("items", {})
    items, failed, streak, ok = dict(old), [], 0, 0
    for s in db.scalars(select(Stock).where(Stock.in_watchlist.is_(True), Stock.exchange.in_(["NSE", "BSE"]))).all():
        if streak >= 3:
            failed.append(s.symbol); continue
        try:
            items[s.symbol] = fetch(s.yf_symbol)
            streak, ok = 0, ok + 1
        except Exception as e:                                         # network, parsing, rate limit: keep the older numbers
            streak += 1; failed.append(s.symbol); log.warning("Fundamentals failed for %s: %s", s.symbol, type(e).__name__)
        _time.sleep(pause)
    if ok:
        try:
            FUND_FILE.parent.mkdir(parents=True, exist_ok=True)
            FUND_FILE.write_text(json.dumps({"fetched_at": datetime.now(timezone.utc).isoformat(), "items": items}), encoding="utf-8")
        except OSError:
            log.warning("Could not save fundamentals")
    return {"ok": ok, "failed": failed}


# ---------- summary for alerts and the brief (cached briefly: it re-reads every candle) ----------
_cache: dict = {}


def summary(db: Session) -> dict:
    key = db.scalar(select(PriceDaily.date).order_by(PriceDaily.date.desc()).limit(1))
    hit = _cache.get("v")
    if hit and hit[0] == key and _time.monotonic() - hit[1] < 600:
        return hit[2]
    res = analyze(db)
    _cache["v"] = (key, _time.monotonic(), res)
    return res
