"""Long-term weekly track: trend stage per stock, business flags, a per-stock detail, and a back-test of the rule."""
import threading

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.config import get_settings
from app.db.models import Stock
from app.db.session import SessionLocal, get_db
from app.services import lt_backtest, longterm

router = APIRouter(prefix="/longterm", tags=["longterm"], dependencies=[Depends(current_user)])
_lock = threading.Lock()
_state = {"bt": {"running": False, "error": None}, "fund": {"running": False, "error": None, "result": None}}


@router.get("")
def overview(db: Session = Depends(get_db)):
    res = longterm.analyze(db)
    res["fundamentals_running"] = _state["fund"]["running"]
    return res


@router.get("/backtest")
def backtest_result():
    return {"running": _state["bt"]["running"], "error": _state["bt"]["error"], "result": lt_backtest.load_result()}


@router.post("/backtest/run", status_code=202)
def run_backtest():
    _start("bt", lambda db: lt_backtest.run_and_save(db))
    return {"started": True}


@router.post("/fundamentals/refresh", status_code=202)
def refresh_fundamentals():
    _start("fund", lambda db: _state["fund"].update(result=longterm.refresh_fundamentals(db)))
    return {"started": True}


@router.get("/{symbol}")
def detail(symbol: str, db: Session = Depends(get_db)):
    s = db.scalar(select(Stock).where(Stock.symbol == symbol.upper(), Stock.exchange.in_(["NSE", "BSE"])).limit(1))
    if s is None:
        raise HTTPException(404, "Not an Indian stock in your watchlist")
    row = next((r for r in longterm.analyze(db)["rows"] if r["symbol"] == s.symbol), None)
    cfg = get_settings()
    rules = longterm.RULES
    cap = cfg.capital * rules["max_position_pct"] / 100
    price = row["price"] if row else None
    guide = {"max_amount": round(cap), "tranche_amount": round(cap / rules["tranches"]), "tranches": rules["tranches"],
             "review_price_drawdown": round(price * (1 - rules["review_drawdown_pct"] / 100), 2) if price else None, **rules}
    return {"symbol": s.symbol, "name": s.name, "sector": s.sector, "row": row, "series": longterm.series(db, s.symbol), "guide": guide,
            "enough_history": row is not None}


def _start(kind: str, job) -> None:
    with _lock:
        if _state[kind]["running"]:
            raise HTTPException(409, "Already running.")
        _state[kind]["running"] = True

    def run():
        db = SessionLocal()
        try:
            job(db); _state[kind]["error"] = None
        except Exception as e:
            _state[kind]["error"] = str(e)[:200]
        finally:
            db.close(); _state[kind]["running"] = False
    threading.Thread(target=run, daemon=True).start()
