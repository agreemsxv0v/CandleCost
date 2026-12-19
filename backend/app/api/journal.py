from collections import defaultdict
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import crypto
from app.api.deps import current_user
from app.db.models import JournalTrade, Stock
from app.db.session import get_db
from app.services.limits import today_ist

router = APIRouter(prefix="/journal", tags=["journal"], dependencies=[Depends(current_user)])

Emotion = Literal["Calm", "Confident", "Anxious", "FOMO", "Greedy"]
MISTAKES = {"Chasing", "Early entry", "Moved stop", "Oversized", "Ignored rules", "Exited early", "Revenge trade"}


class TradeIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9&\-\.]+$")
    entry_date: date
    entry_price: float = Field(gt=0)
    stop: float = Field(gt=0)
    target: float | None = Field(default=None, gt=0)
    shares: int = Field(gt=0, le=10_000_000)
    emotion: Emotion = "Calm"
    followed_plan: bool = True
    mistakes: list[str] = []
    note: str = Field(default="", max_length=1000)


class TradeEdit(BaseModel):
    stop: float | None = Field(default=None, gt=0)
    target: float | None = Field(default=None, gt=0)
    exit_date: date | None = None
    exit_price: float | None = Field(default=None, gt=0)
    emotion: Emotion | None = None
    followed_plan: bool | None = None
    mistakes: list[str] | None = None
    note: str | None = Field(default=None, max_length=1000)
    reopen: bool = False


def _check_date(d: date | None, what: str) -> None:
    """A trade date must be a real, past or present trading day: a future or weekend date would corrupt the limits and the stats."""
    if d is None:
        return
    if d > today_ist():
        raise HTTPException(422, f"The {what} date cannot be in the future.")
    if d.weekday() >= 5:
        raise HTTPException(422, f"The {what} date {d} is a weekend; the market is closed on Saturday and Sunday.")


def _clean_mistakes(m: list[str]) -> str:
    bad = [x for x in m if x not in MISTAKES]
    if bad:
        raise HTTPException(422, f"Unknown mistake tag: {bad[0]}. Allowed: {', '.join(sorted(MISTAKES))}")
    return ",".join(dict.fromkeys(m))


def _r(t: JournalTrade) -> float | None:
    risk = t.entry_price - t.stop
    return round((t.exit_price - t.entry_price) / risk, 2) if t.exit_price is not None and risk > 0 else None


def _out(t: JournalTrade) -> dict:
    return {"id": t.id, "symbol": t.symbol, "entry_date": str(t.entry_date), "entry_price": t.entry_price, "stop": t.stop, "target": t.target,
            "shares": t.shares, "exit_date": str(t.exit_date) if t.exit_date else None, "exit_price": t.exit_price, "status": "closed" if t.exit_price is not None else "open",
            "r": _r(t), "pnl": round((t.exit_price - t.entry_price) * t.shares, 2) if t.exit_price is not None else None, "emotion": t.emotion,
            "followed_plan": t.followed_plan, "mistakes": [m for m in t.mistakes.split(",") if m], "note": crypto.decrypt(t.note)}


def _avg(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 2) if xs else None


@router.get("")
def list_trades(db: Session = Depends(get_db)):
    trades = db.scalars(select(JournalTrade).order_by(JournalTrade.entry_date.desc(), JournalTrade.id.desc())).all()
    items = [_out(t) for t in trades]
    closed = [i for i in items if i["status"] == "closed"]
    followed = [i["r"] for i in closed if i["followed_plan"] and i["r"] is not None]
    broken = [i["r"] for i in closed if not i["followed_plan"] and i["r"] is not None]
    by_emotion: dict[str, list[float]] = defaultdict(list)
    for i in closed:
        by_emotion[i["emotion"]].append(i["r"])
    # Cooling-off: two losing closes in a row (most recent exits first).
    recent = sorted(closed, key=lambda i: (i["exit_date"], i["id"]), reverse=True)[:2]
    cooling = len(recent) == 2 and all(i["r"] < 0 for i in recent)
    wins = [i for i in closed if i["r"] > 0]
    return {"trades": items, "stats": {
        "total": len(items), "open": len(items) - len(closed), "closed": len(closed),
        "plan_followed_pct": round(100 * sum(i["followed_plan"] for i in closed) / len(closed)) if closed else None,
        "avg_r_followed": _avg(followed), "avg_r_broken": _avg(broken), "avg_r": _avg([i["r"] for i in closed]),
        "win_rate": round(100 * len(wins) / len(closed)) if closed else None,
        "by_emotion": [{"emotion": k, "avg_r": _avg(v), "trades": len(v)} for k, v in by_emotion.items()],
        "cooling_off": cooling}}


@router.post("", status_code=201)
def add_trade(body: TradeIn, db: Session = Depends(get_db)):
    if body.stop >= body.entry_price:
        raise HTTPException(422, "The stop must be below the entry price (this journal logs long trades).")
    symbol = body.symbol.upper()
    stock = db.scalar(select(Stock).where(Stock.symbol == symbol, Stock.exchange != "US"))
    if not stock:
        # US stocks are left out on purpose: the limits add up rupees, and a dollar loss would be counted as rupees
        raise HTTPException(422, f"{symbol} is not an Indian stock on your watchlist. Add it to the watchlist first (US stocks cannot be journaled).")
    _check_date(body.entry_date, "entry")
    data = body.model_dump(exclude={"mistakes", "symbol", "note"})
    t = JournalTrade(**data, symbol=body.symbol.upper(), mistakes=_clean_mistakes(body.mistakes), note=crypto.encrypt(body.note))  # private text is stored encrypted
    db.add(t)
    db.commit()
    return _out(t)


@router.patch("/{trade_id}")
def edit_trade(trade_id: int, body: TradeEdit, db: Session = Depends(get_db)):
    t = db.get(JournalTrade, trade_id)
    if not t:
        raise HTTPException(404, "Trade not found")
    data = body.model_dump(exclude_unset=True, exclude={"reopen", "mistakes", "note"})
    _check_date(body.exit_date, "exit")
    for k, v in data.items():
        if v is not None:
            setattr(t, k, v)
    if body.note is not None:
        t.note = crypto.encrypt(body.note)
    if body.mistakes is not None:
        t.mistakes = _clean_mistakes(body.mistakes)
    if body.reopen:
        t.exit_date = t.exit_price = None
    if (t.exit_price is None) != (t.exit_date is None):
        raise HTTPException(422, "Give both the exit date and the exit price to close a trade.")
    if t.exit_date and t.exit_date < t.entry_date:
        raise HTTPException(422, "The exit date cannot be before the entry date.")
    if t.stop >= t.entry_price:
        raise HTTPException(422, "The stop must be below the entry price.")
    db.commit()
    return _out(t)


@router.delete("/{trade_id}", status_code=204)
def delete_trade(trade_id: int, db: Session = Depends(get_db)):
    t = db.get(JournalTrade, trade_id)
    if not t:
        raise HTTPException(404, "Trade not found")
    db.delete(t)
    db.commit()
