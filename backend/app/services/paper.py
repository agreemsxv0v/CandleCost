"""Paper trading: practice trades the app follows for you, with the same rules as the back-test.

  take()   : record an idea seen at today's close. It waits as "pending".
  update() : run after each price update. A pending trade enters at the NEXT day's open (stop 2 x ATR below, target 2R above),
             then closes on its stop, its target, or after 20 trading days. Re-running is safe: it recomputes from the stored candles.
"""
from datetime import date

import numpy as np
import pandas as pd
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import PaperTrade, PriceDaily, Stock
from app.services import backtest, indicators, risk


def _frame(db: Session, symbol: str) -> pd.DataFrame | None:
    # a symbol listed on both exchanges always uses NSE prices, so the choice is never random
    st = db.scalar(select(Stock).where(Stock.symbol == symbol, Stock.exchange.in_(["NSE", "BSE"])).order_by(case((Stock.exchange == "NSE", 0), else_=1)))
    if not st:
        return None
    rows = db.execute(select(PriceDaily.date, PriceDaily.open, PriceDaily.high, PriceDaily.low, PriceDaily.close, PriceDaily.volume)
                      .where(PriceDaily.stock_id == st.id).order_by(PriceDaily.date)).all()
    return pd.DataFrame(rows, columns=["date", "open", "high", "low", "close", "volume"]) if rows else None


def stale_reason(db: Session, symbol: str, now=None) -> str | None:
    """Why a paper trade must not be taken now, or None. If the stored prices are behind, the days after the idea already exist
    and the trade would be decided by hindsight, which would flatter the results."""
    from app.services.pipeline import freshness, weekdays_between
    df = _frame(db, symbol.upper())
    if df is None:
        return None
    newest = df["date"].iloc[-1]
    expected = date.fromisoformat(freshness(db, now)["expected"])
    behind = weekdays_between(newest, expected)
    if behind >= 1:
        return (f"{symbol.upper()}'s newest stored price is {newest}, {behind} trading day(s) behind. Update prices first, so the trade starts from today's "
                "data and not from days that have already happened. (If the market was closed yesterday, try again after the next update.)")
    return None


def take(db: Session, symbol: str, setup: dict | None) -> PaperTrade:
    """Create a pending trade from the latest stored close. Raises ValueError with a plain message if it cannot be taken."""
    cfg = get_settings()
    symbol = symbol.upper()
    df = _frame(db, symbol)
    if df is None or len(df) < 30:
        raise ValueError(f"{symbol} has no usable price history.")
    if db.scalar(select(PaperTrade.id).where(PaperTrade.symbol == symbol, PaperTrade.status.in_(["pending", "open"]))):
        raise ValueError(f"You already have a paper trade running in {symbol}.")
    atr = float(indicators.atr(df).iloc[-1])
    last = float(df["close"].iloc[-1])
    card = risk.size_position(last, last - atr * cfg.atr_stop_multiple, cfg.capital, cfg.risk_per_trade_pct, cfg.max_position_pct, cfg.reward_risk, cfg.charges_pct)
    if not card or not card["affordable"]:
        raise ValueError(f"{symbol} is too expensive for your capital and 1% risk setting, so no shares could be sized.")
    t = PaperTrade(symbol=symbol, setup_type=(setup or {}).get("type", "Manual"), setup_label=(setup or {}).get("label", "Manual idea"),
                   signal_date=df["date"].iloc[-1], atr=atr, status="pending")
    db.add(t); db.commit()
    return t


def update(db: Session) -> dict:
    """Move pending trades to open and open trades to closed when the stored candles say so."""
    cfg = get_settings()
    changed = {"opened": 0, "closed": 0}
    frames: dict[str, pd.DataFrame | None] = {}
    for t in db.scalars(select(PaperTrade).where(PaperTrade.status.in_(["pending", "open"])).order_by(PaperTrade.id)).all():
        if t.symbol not in frames:
            frames[t.symbol] = _frame(db, t.symbol)
        df = frames[t.symbol]
        if df is None:
            continue
        dates = list(df["date"])
        i = max((k for k, d in enumerate(dates) if d <= t.signal_date), default=None)
        if i is None or i + 1 >= len(df):
            continue                                                  # the entry day has not happened yet
        j = i + 1
        entry = float(df["open"].iloc[j]); riskps = t.atr * cfg.atr_stop_multiple
        stop, target = entry - riskps, entry + riskps * cfg.reward_risk
        if t.status == "pending":
            card = risk.size_position(entry, stop, cfg.capital, cfg.risk_per_trade_pct, cfg.max_position_pct, cfg.reward_risk, cfg.charges_pct)
            t.entry_date, t.entry_price, t.stop, t.target = dates[j], round(entry, 2), round(stop, 2), round(target, 2)
            if not card or not card["affordable"]:
                t.status, t.exit_reason, t.shares, t.exit_date = "closed", "skipped", 0, dates[j]
                changed["closed"] += 1
                continue
            t.shares, t.status = int(card["shares"]), "open"
            changed["opened"] += 1
        res = backtest.walk(df, j, t.entry_price, t.stop, t.target)
        if res is None:
            continue
        px, reason, k = res
        t.status, t.exit_price, t.exit_reason, t.exit_date, t.days = "closed", round(px, 2), reason, dates[k], k - j + 1
        t.r_multiple = round(backtest.trade_r(t.entry_price, px, riskps, cfg.charges_pct), 3)
        t.pnl = round(t.shares * (px - t.entry_price) - t.shares * t.entry_price * cfg.charges_pct / 100, 2)
        changed["closed"] += 1
    db.commit()
    return changed


def open_view(db: Session, t: PaperTrade) -> dict:
    """Mark an open trade to the latest close."""
    df = _frame(db, t.symbol)
    last = float(df["close"].iloc[-1]) if df is not None else None
    risk_ps = (t.entry_price - t.stop) if t.entry_price and t.stop else None
    return {"last": last, "unrealized_r": round((last - t.entry_price) / risk_ps, 2) if last and risk_ps else None,
            "unrealized_pnl": round(t.shares * (last - t.entry_price)) if last and t.shares else None,
            "to_stop_pct": round((last / t.stop - 1) * 100, 1) if last and t.stop else None,
            "to_target_pct": round((t.target / last - 1) * 100, 1) if last and t.target else None}


def summary(closed: list[PaperTrade]) -> dict:
    done = [t for t in closed if t.exit_reason != "skipped" and t.r_multiple is not None]
    s = backtest.stats([{"r": t.r_multiple, "reason": t.exit_reason, "days": t.days or 0, "ret_pct": 100 * (t.exit_price / t.entry_price - 1)} for t in done])
    s["pnl"] = round(sum(t.pnl or 0 for t in done))
    return s


def equity(closed: list[PaperTrade]) -> list[dict]:
    done = sorted((t for t in closed if t.exit_reason != "skipped" and t.r_multiple is not None), key=lambda t: (t.exit_date, t.id))
    out, r, p = [], 0.0, 0.0
    for t in done:
        r += t.r_multiple; p += t.pnl or 0
        out.append({"date": str(t.exit_date), "r": round(r, 2), "pnl": round(p)})
    return out
