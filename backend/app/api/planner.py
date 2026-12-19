from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.scanner import build_scan
from app.config import get_settings
from app.db.models import PriceDaily, Stock
from app.db.session import get_db
from app.services import limits, risk

router = APIRouter(prefix="/planner", tags=["planner"], dependencies=[Depends(current_user)])


class PlanIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    entry: float = Field(gt=0)
    stop: float = Field(gt=0)
    target: float | None = Field(default=None, gt=0)


def _check(label: str, ok: bool, detail: str, warn: bool = False) -> dict:
    return {"label": label, "level": "ok" if ok else ("warn" if warn else "fail"), "detail": detail}


@router.post("/check")
def check_plan(body: PlanIn, db: Session = Depends(get_db)):
    """Size a trade you have in mind and test it against the risk rules. Nothing is saved or placed."""
    cfg = get_settings()
    stock = db.scalar(select(Stock).where(Stock.symbol == body.symbol.upper(), Stock.exchange != "US", Stock.in_watchlist.is_(True)))
    if not stock:
        raise HTTPException(404, f"{body.symbol.upper()} is not an Indian stock in your watchlist")
    scan_row = next((r for r in build_scan(db, "IN") if r["symbol"] == stock.symbol), None)
    last = db.scalar(select(PriceDaily.close).where(PriceDaily.stock_id == stock.id).order_by(PriceDaily.date.desc()).limit(1))
    atr = (scan_row or {}).get("risk", {}) and scan_row["risk"]["atr"]
    card = risk.size_position(body.entry, body.stop, cfg.capital, cfg.risk_per_trade_pct, cfg.max_position_pct, cfg.reward_risk, cfg.charges_pct, body.target)
    if card is None:
        raise HTTPException(422, "The stop must be below the entry, and both must be positive.")

    checks = []
    verdict = scan_row["verdict"] if scan_row else "No data"
    checks.append(_check("Stock passes the Minervini Trend Template", verdict == "Pass", f"{verdict}" + (f" ({scan_row['met']}/{scan_row['total']} rules)" if scan_row and scan_row['rules'] else ""), warn=verdict == "Watch"))
    checks.append(_check("Position is affordable within your limits", card["affordable"], f"{card['shares']} shares, {card['position_pct']}% of capital (cap {cfg.max_position_pct:g}%)"))
    checks.append(_check(f"Risk per trade is {cfg.risk_per_trade_pct:g}% or less", card["max_loss_pct"] <= cfg.risk_per_trade_pct * 1.1 and card["affordable"],
                         f"Max loss {card['max_loss_pct']}% of capital including charges", warn=card["affordable"]))
    checks.append(_check(f"Reward is at least {cfg.reward_risk:g}× the risk", card["rr"] >= cfg.reward_risk, f"R:R {card['rr']}:1"))
    if last:
        gap = abs(body.entry / last - 1) * 100
        checks.append(_check("Entry is near the latest close (not chasing)", gap <= 3, f"{gap:.1f}% away from the last close of {last:.2f}", warn=gap <= 6))
    if atr:
        mult = (body.entry - body.stop) / atr
        checks.append(_check("Stop is not tighter than 1× average daily range", mult >= 1, f"Stop is {mult:.1f}× the 14-day ATR ({atr}) away; a normal day's swing could trigger it", warn=mult >= 0.7))
    else:
        # no price history to measure the daily range: still catch a stop so tight that any wiggle hits it
        pct = card["stop_pct"]
        checks.append(_check("Stop is not inside normal daily noise", pct >= 1, f"Stop is only {pct}% below the entry; a normal day's swing could trigger it", warn=pct >= 0.5))
    for label, level, detail in limits.trade_checks(db, card["position_value"]):
        checks.append({"label": label, "level": level, "detail": detail})
    from app.services import news
    nf = news.flag_for(stock.symbol)
    if nf and nf["flag"] == "caution":
        checks.append({"label": "No worrying headlines in the last 3 days", "level": "warn", "detail": "Read these first: " + "; ".join(nf["top"])[:200] + " (a flag, not a prediction)"})
    else:
        checks.append({"label": "No worrying headlines in the last 3 days", "level": "ok", "detail": "none found" if nf else "not checked yet (the nightly update checks stocks that pass the rules)"})
    worst = "fail" if any(c["level"] == "fail" for c in checks) else "warn" if any(c["level"] == "warn" for c in checks) else "ok"
    return {"symbol": stock.symbol, "name": stock.name, "currency": stock.currency, "last_close": last, "atr": atr, "capital": cfg.capital,
            "card": card, "checks": checks, "overall": worst}
