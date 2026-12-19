import copy
import time
from typing import Literal

import pandas as pd
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.db.models import PriceDaily, Stock
from app.db.session import get_db
from app.config import get_settings
from app.services import candles, news, pipeline, risk, screener, setups

router = APIRouter(prefix="/scanner", tags=["scanner"], dependencies=[Depends(current_user)])


def _extra(df: pd.DataFrame) -> dict:
    """Facts shown on the Today cards. Anything that needs more history than we have is None."""
    c, v = df["close"], df["volume"]
    out = {"change_pct": None, "spark": [round(float(x), 2) for x in c.tail(60)], "vol_ratio": None, "below_high_pct": None, "above50": None, "above200": None}
    if len(c) >= 2:
        out["change_pct"] = round(float(c.iloc[-1] / c.iloc[-2] - 1) * 100, 2)
    if len(v) >= 21 and v.tail(21).iloc[:-1].mean() > 0:
        out["vol_ratio"] = round(float(v.iloc[-1] / v.tail(21).iloc[:-1].mean()), 2)
    if len(c) >= 50:
        out["above50"] = bool(c.iloc[-1] > c.tail(50).mean())
    if len(c) >= 200:
        out["above200"] = bool(c.iloc[-1] > c.tail(200).mean())
    if len(df) >= 252:
        out["below_high_pct"] = round(float(1 - c.iloc[-1] / df["high"].tail(252).max()) * 100, 1)
    return out


_cache: dict = {}
CACHE_SECONDS = 300


def _stamp(db: Session) -> tuple:
    """Changes whenever prices or the watchlist change, so a cached scan can never be stale."""
    cfg = get_settings()
    n, last_id, last_day = db.execute(select(func.count(PriceDaily.id), func.max(PriceDaily.id), func.max(PriceDaily.date))).one()
    wl = tuple(db.scalars(select(Stock.id).where(Stock.in_watchlist.is_(True)).order_by(Stock.id)).all())
    return (n, last_id, str(last_day), wl, cfg.capital, cfg.risk_per_trade_pct, cfg.max_position_pct, cfg.atr_stop_multiple, cfg.reward_risk, cfg.charges_pct)


def build_scan(db: Session, market: str) -> list[dict]:
    """The scan takes ~1.5 s (every price, every indicator), so pages share one result until the data changes."""
    key, now = _stamp(db), time.monotonic()
    hit = _cache.get(market)
    if hit and hit[0] == key and now - hit[1] < CACHE_SECONDS:
        return [dict(r) for r in hit[2]]
    rows = _build_scan(db, market)
    _cache[market] = (key, now, rows)
    return [dict(r) for r in rows]


def _build_scan(db: Session, market: str) -> list[dict]:
    stocks = db.scalars(select(Stock).where(Stock.in_watchlist.is_(True)).order_by(Stock.symbol)).all()
    frames: dict[int, pd.DataFrame] = {}
    for s in stocks:
        rows = db.execute(select(PriceDaily.date, PriceDaily.open, PriceDaily.high, PriceDaily.low, PriceDaily.close, PriceDaily.volume)
                          .where(PriceDaily.stock_id == s.id).order_by(PriceDaily.date)).all()
        frames[s.id] = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close", "volume"])

    out: list[dict] = []
    # Relative strength is ranked inside one market only: an Indian stock is never ranked against Apple.
    for group, label in (("IN", "India"), ("US", "US")):
        members = [s for s in stocks if (s.exchange == "US") == (group == "US")]
        if market != "ALL" and market != group:
            continue
        scores = {s.id: screener.rs_score(frames[s.id]["close"]) for s in members}
        ratings = screener.rs_ratings(scores)
        for s in members:
            df = frames[s.id]
            rules = screener.trend_template(df, ratings[s.id])
            base = {"symbol": s.symbol, "name": s.name, "exchange": s.exchange, "market": group, "currency": s.currency,
                    "price": round(float(df["close"].iloc[-1]), 2) if len(df) else None, "as_of": str(df["date"].iloc[-1]) if len(df) else None,
                    **_extra(df), "candles": candles.detect(df, lookback=3), "rs": ratings[s.id], "peers": len(members), "rs_reliable": len(members) >= screener.T["min_peers"]}
            cfg = get_settings()
            card = risk.risk_card(df, cfg.capital, cfg.risk_per_trade_pct, cfg.max_position_pct, cfg.atr_stop_multiple, cfg.reward_risk, cfg.charges_pct) if group == "IN" else None
            base["risk"] = card
            if rules is None:
                out.append({**base, "verdict": "No data", "met": 0, "total": 8, "rules": [], "note": f"Needs {screener.T['min_bars']} days of prices, has {len(df)}."})
            else:
                v = screener.verdict(rules)
                base["setup"] = setups.detect_setup(df, v, base["candles"]) if group == "IN" else None
                out.append({**base, "verdict": v, "met": sum(r.ok for r in rules), "total": len(rules),
                            "rules": [r.__dict__ for r in rules], "note": None})
    order = {"Pass": 0, "Watch": 1, "Fail": 2, "No data": 3}
    out.sort(key=lambda r: (order[r["verdict"]], -r["met"], -(r["rs"] or 0)))
    return out


@router.get("")
def scan(market: Literal["IN", "US", "ALL"] = Query("IN"), db: Session = Depends(get_db)):
    return build_scan(db, market)


@router.get("/today")
def today(market: Literal["IN", "US", "ALL"] = Query("IN"), db: Session = Depends(get_db)):
    """Everything the Today page needs, derived from the same scan so the two pages can never disagree."""
    rows = build_scan(db, market)
    judged = [r for r in rows if r["verdict"] != "No data"]
    # Funnel: how many stocks are still standing after each rule, applied in order.
    alive, funnel = judged, [{"label": "Stocks scanned", "value": len(judged)}]
    for i in range(8):
        alive = [r for r in alive if r["rules"][i]["ok"]]
        funnel.append({"label": judged[0]["rules"][i]["label"] if judged else f"Rule {i + 1}", "value": len(alive)})
    a50 = [r["above50"] for r in judged if r["above50"] is not None]
    a200 = [r["above200"] for r in judged if r["above200"] is not None]
    pct50 = round(100 * sum(a50) / len(a50)) if a50 else None
    pct200 = round(100 * sum(a200) / len(a200)) if a200 else None
    mood = None if pct50 is None else "Risk-on" if pct50 >= 60 else "Mixed" if pct50 >= 40 else "Risk-off"
    dates = [r["as_of"] for r in rows if r["as_of"]]
    news_flags = news.flags_for([r["symbol"] for r in judged if r["verdict"] in ("Pass", "Watch") or r.get("setup")])
    for r in judged:
        if r["symbol"] in news_flags:
            r["news"] = news_flags[r["symbol"]]        # a caution flag only; it never changes a verdict or a setup
    gate = pipeline.gate(db)       # stale or unchecked data: never show buy ideas, say why instead
    return {"as_of": max(dates) if dates else None, "scanned": len(judged), "unjudged": len(rows) - len(judged), "gate": gate,
            "setups": [] if gate["blocked"] else [r for r in judged if r.get("setup")],
            "passes": [r for r in judged if r["verdict"] == "Pass"], "watch": [r for r in judged if r["verdict"] == "Watch"],
            "funnel": funnel, "breadth": {"above50": pct50, "above200": pct200, "mood": mood}}
