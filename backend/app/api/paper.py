from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api import scanner
from app.api.deps import current_user
from app.config import get_settings
from app.db.models import PaperTrade
from app.db.session import get_db
from app.services import backtest, paper

router = APIRouter(prefix="/paper", tags=["paper"], dependencies=[Depends(current_user)])


class TakeIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9&\-\.]+$")


def _row(t: PaperTrade, extra: dict | None = None) -> dict:
    return {"id": t.id, "symbol": t.symbol, "setup": t.setup_label, "type": t.setup_type, "status": t.status, "signal_date": str(t.signal_date),
            "entry_date": str(t.entry_date) if t.entry_date else None, "entry": t.entry_price, "stop": t.stop, "target": t.target, "shares": t.shares,
            "exit_date": str(t.exit_date) if t.exit_date else None, "exit": t.exit_price, "reason": t.exit_reason, "days": t.days,
            "r": t.r_multiple, "pnl": t.pnl, **(extra or {})}


@router.get("")
def overview(db: Session = Depends(get_db)):
    trades = db.scalars(select(PaperTrade).order_by(PaperTrade.id.desc())).all()
    closed = [t for t in trades if t.status == "closed"]
    cfg = get_settings()
    return {"pending": [_row(t) for t in trades if t.status == "pending"],
            "open": [_row(t, paper.open_view(db, t)) for t in trades if t.status == "open"],
            "closed": [_row(t) for t in sorted(closed, key=lambda t: (t.exit_date, t.id), reverse=True)[:100]],
            "summary": paper.summary(closed), "equity": paper.equity(closed),
            "rules": {"stop_atr": cfg.atr_stop_multiple, "reward_risk": cfg.reward_risk, "max_hold_days": backtest.MAX_HOLD, "charges_pct": cfg.charges_pct,
                      "capital": cfg.capital, "risk_pct": cfg.risk_per_trade_pct}}


@router.post("", status_code=201)
def take(body: TakeIn, db: Session = Depends(get_db)):
    sym = body.symbol.upper()
    row = next((r for r in scanner.build_scan(db, "IN") if r["symbol"] == sym), None)    # the server decides what the setup is, not the browser
    if row is None:
        raise HTTPException(404, f"{sym} is not on your India watchlist.")
    why = paper.stale_reason(db, sym)
    if why:
        raise HTTPException(409, why)
    try:
        t = paper.take(db, sym, row.get("setup"))
    except ValueError as e:
        raise HTTPException(409, str(e))
    paper.update(db)
    db.refresh(t)
    return _row(t)


@router.post("/refresh")
def refresh(db: Session = Depends(get_db)):
    return paper.update(db)


@router.delete("/{trade_id}", status_code=204)
def remove(trade_id: int, db: Session = Depends(get_db)):
    t = db.get(PaperTrade, trade_id)
    if not t:
        raise HTTPException(404, "No such paper trade")
    if t.status != "pending":
        # an entered or finished trade is part of the honest record; deleting losers would flatter the results
        raise HTTPException(409, "Only a trade that is still waiting for its entry can be cancelled. Open and closed trades stay in your record.")
    db.delete(t); db.commit()
