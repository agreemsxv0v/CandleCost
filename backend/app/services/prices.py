from datetime import date, timedelta

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import PriceDaily, Stock
from app.services.sources import PriceSource
from app.services.validation import clean_candles

EXCHANGE_SUFFIX = {"NSE": ".NS", "BSE": ".BO", "US": ""}
EXCHANGE_CURRENCY = {"NSE": "INR", "BSE": "INR", "US": "USD"}


def build_yf_symbol(symbol: str, exchange: str) -> str:
    return symbol.upper() + EXCHANGE_SUFFIX[exchange]


def last_price_date(db: Session, stock_id: int) -> date | None:
    return db.scalar(select(func.max(PriceDaily.date)).where(PriceDaily.stock_id == stock_id))


def upsert_candles(db: Session, stock: Stock, df: pd.DataFrame, source: str) -> tuple[int, int]:
    """Insert new days, update days whose values changed. Returns (inserted, updated)."""
    if df.empty:
        return 0, 0
    existing = {r.date: r for r in db.scalars(select(PriceDaily).where(PriceDaily.stock_id == stock.id, PriceDaily.date >= df["date"].min()))}
    ins = upd = 0
    for r in df.itertuples(index=False):
        row = existing.get(r.date)
        vals = dict(open=float(r.open), high=float(r.high), low=float(r.low), close=float(r.close), volume=int(r.volume))
        if row is None:
            db.add(PriceDaily(stock_id=stock.id, date=r.date, source=source, **vals))
            ins += 1
        elif any(abs(getattr(row, k) - v) > 1e-9 for k, v in vals.items()):
            for k, v in vals.items():
                setattr(row, k, v)
            row.source = source
            upd += 1
    db.commit()
    return ins, upd


def refresh_prices(db: Session, stock: Stock, source: PriceSource) -> dict:
    """Fetch what is missing (plus a 5-day overlap so recent corrections are caught), validate, store."""
    last = last_price_date(db, stock.id)
    start = (last - timedelta(days=5)) if last else None
    raw = source.fetch(stock.yf_symbol, start)
    df, issues = clean_candles(raw)
    ins, upd = upsert_candles(db, stock, df, source.name)
    return {"inserted": ins, "updated": upd, "issues": issues, "last_date": str(df["date"].max()) if len(df) else None}


def add_stock(db: Session, symbol: str, exchange: str, source: PriceSource) -> Stock:
    yf_symbol = build_yf_symbol(symbol, exchange)
    stock = Stock(symbol=symbol.upper(), exchange=exchange, yf_symbol=yf_symbol, currency=EXCHANGE_CURRENCY[exchange])
    db.add(stock)
    db.flush()
    refresh_prices(db, stock, source)  # raises SourceError if the ticker has no data; caller rolls back
    meta = source.meta(yf_symbol)
    stock.name, stock.sector = meta.name or symbol.upper(), meta.sector
    db.commit()
    return stock
