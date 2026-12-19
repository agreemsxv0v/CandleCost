"""Discover: stocks in the news that you do not watch yet (India and US), and a one-click way to add one."""
import threading
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.stocks import _summary
from app.config import get_settings
from app.db.session import SessionLocal, get_db
from app.services import discover, news
from app.services.prices import add_stock
from app.services.sources import PriceSource, SourceError, get_source

router = APIRouter(prefix="/discover", tags=["discover"], dependencies=[Depends(current_user)])
_lock = threading.Lock()
_state = {m: {"running": False, "error": None} for m in ("IN", "US")}
Market = Literal["IN", "US"]


class AddIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9&\-\.]+$")
    market: Market = "IN"


@router.get("")
def overview(market: Market = "IN", db: Session = Depends(get_db)):
    return {**discover.current(db, market), "running": _state[market]["running"], "error": _state[market]["error"], "enabled": get_settings().discover_enabled}


@router.post("/scan", status_code=202)
def run_scan(market: Market = "IN"):
    if not get_settings().discover_enabled:
        raise HTTPException(409, "The discovery scan is switched off (DISCOVER_ENABLED=false).")
    with _lock:
        if _state[market]["running"]:
            raise HTTPException(409, "A scan is already running.")
        _state[market]["running"] = True

    def job():
        db = SessionLocal()
        try:
            discover.scan(db, market=market); _state[market]["error"] = None
        except Exception as e:
            _state[market]["error"] = str(e)[:200]
        finally:
            db.close(); _state[market]["running"] = False
    threading.Thread(target=job, daemon=True).start()
    return {"started": True}


@router.post("/add", status_code=201)
def add(body: AddIn, db: Session = Depends(get_db), source: PriceSource = Depends(get_source)):
    """Put a discovered stock on the watchlist. From then on it goes through the nightly pipeline like the others."""
    sym, us = body.symbol.upper(), body.market == "US"
    if sym not in discover.universe_for(body.market):
        raise HTTPException(404, f"{sym} is not in the {'US' if us else 'NSE'} company list.")
    try:
        stock = add_stock(db, sym, "US" if us else "NSE", source)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"{sym} is already in your watchlist.")
    except SourceError as e:
        db.rollback()
        raise HTTPException(422, f"Could not load prices for {sym}: {e}")
    if not us and get_settings().news_enabled:
        try:
            news.refresh(db, [sym], force=True)        # first news check now, not tomorrow
        except Exception:
            pass
    nxt = ("Added. It now appears on Watchlist with its chart and prices. US stocks get prices and charts only: the rules scanner, setups, planner and "
           "paper trading are built for Indian stocks.") if us else \
          "Added. It now appears on Watchlist, Rules scanner and Long-term, and the nightly update runs all nine pipeline steps for it."
    return {**_summary(db, stock), "next": nxt}
