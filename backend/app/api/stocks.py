from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.db.models import PriceDaily, Stock
from app.db.session import get_db
from app.services import candles as candle_reader, indicators
from app.services.prices import add_stock, refresh_prices
from app.services.sources import PriceSource, SourceError, get_source

import pandas as pd

router = APIRouter(prefix="/stocks", tags=["stocks"], dependencies=[Depends(current_user)])

RANGE_DAYS = {"1w": 5, "1m": 21, "3m": 63, "6m": 126, "1y": 252}


class StockIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9&\-\.]+$")
    exchange: Literal["NSE", "BSE", "US"] = "NSE"


def _get(db: Session, symbol: str) -> Stock:
    stock = db.scalar(select(Stock).where(Stock.symbol == symbol.upper().split(".")[0], Stock.in_watchlist.is_(True)))
    if not stock:
        raise HTTPException(404, f"{symbol.upper()} is not in your watchlist")
    return stock


def _summary(db: Session, s: Stock) -> dict:
    rows = db.execute(select(PriceDaily.date, PriceDaily.close).where(PriceDaily.stock_id == s.id).order_by(PriceDaily.date.desc()).limit(2)).all()
    price = rows[0].close if rows else None
    chg = round((rows[0].close / rows[1].close - 1) * 100, 2) if len(rows) == 2 else None
    return {"symbol": s.symbol, "exchange": s.exchange, "name": s.name, "sector": s.sector, "currency": s.currency,
            "price": price, "change_pct": chg, "as_of": str(rows[0].date) if rows else None}


@router.get("")
def list_stocks(db: Session = Depends(get_db)):
    return [_summary(db, s) for s in db.scalars(select(Stock).where(Stock.in_watchlist.is_(True)).order_by(Stock.symbol))]


@router.post("", status_code=201)
def create_stock(body: StockIn, db: Session = Depends(get_db), source: PriceSource = Depends(get_source)):
    try:
        stock = add_stock(db, body.symbol, body.exchange, source)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"{body.symbol.upper()} ({body.exchange}) is already in your watchlist")
    except SourceError as e:
        db.rollback()
        raise HTTPException(422, f"Could not load prices for {body.symbol.upper()} on {body.exchange}: {e}")
    return _summary(db, stock)


@router.get("/{symbol}")
def get_stock(symbol: str, db: Session = Depends(get_db)):
    return _summary(db, _get(db, symbol))


@router.delete("/{symbol}", status_code=204)
def delete_stock(symbol: str, db: Session = Depends(get_db)):
    stock = _get(db, symbol)
    from app.db.models import PaperTrade
    if db.scalar(select(PaperTrade.id).where(PaperTrade.symbol == stock.symbol, PaperTrade.status.in_(["pending", "open"]))):
        raise HTTPException(409, f"{stock.symbol} has a paper trade running. Let it finish (or cancel it if it is still waiting) before removing the stock.")
    db.delete(stock)
    db.commit()


@router.post("/{symbol}/refresh")
def refresh(symbol: str, db: Session = Depends(get_db), source: PriceSource = Depends(get_source)):
    stock = _get(db, symbol)
    try:
        return refresh_prices(db, stock, source)
    except SourceError as e:
        raise HTTPException(502, str(e))


@router.get("/{symbol}/candles")
def candles(symbol: str, range: Literal["1w", "1m", "3m", "6m", "1y", "all"] = Query("1y"), db: Session = Depends(get_db)):
    stock = _get(db, symbol)
    rows = db.execute(select(PriceDaily.date, PriceDaily.open, PriceDaily.high, PriceDaily.low, PriceDaily.close, PriceDaily.volume)
                      .where(PriceDaily.stock_id == stock.id).order_by(PriceDaily.date)).all()
    if not rows:
        raise HTTPException(404, "No prices stored yet; call POST /stocks/{symbol}/refresh")
    # indicators use the full history, then the visible window is cut (so a 1-week view still has a correct 200-day line)
    df = indicators.compute(pd.DataFrame(rows, columns=["date", "open", "high", "low", "close", "volume"]))
    if range != "all":
        df = df.tail(RANGE_DAYS[range])
    df["time"] = df["date"].astype(str)
    df = df.drop(columns="date").round(4)
    out = df.astype(object).where(df.notna(), None)
    return {"symbol": stock.symbol, "currency": stock.currency, "range": range, "candles": out.to_dict("records")}


@router.get("/{symbol}/patterns")
def patterns(symbol: str, days: int = Query(60, ge=1, le=250), db: Session = Depends(get_db)):
    stock = _get(db, symbol)
    rows = db.execute(select(PriceDaily.date, PriceDaily.open, PriceDaily.high, PriceDaily.low, PriceDaily.close, PriceDaily.volume)
                      .where(PriceDaily.stock_id == stock.id).order_by(PriceDaily.date)).all()
    df = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close", "volume"])
    return {"symbol": stock.symbol, "patterns": candle_reader.detect(df, lookback=days)}
