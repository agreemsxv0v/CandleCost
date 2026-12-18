from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.db.session import get_db
from app.services import alerts, brief, limits

router = APIRouter(tags=["brief"], dependencies=[Depends(current_user)])


@router.get("/brief")
def daily_brief(db: Session = Depends(get_db)):
    return brief.build(db)


@router.get("/limits")
def portfolio_limits(db: Session = Depends(get_db)):
    return limits.portfolio_state(db)


@router.post("/alerts/test")
def test_alert():
    if not alerts.configured():
        raise HTTPException(400, "Telegram is not set up. Add TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID to backend/.env and restart the API.")
    if not alerts.send_telegram("✅ CandleCost test alert. If you can read this, alerts are working."):
        raise HTTPException(502, "Telegram did not accept the message. Check the bot token and chat id.")
    return {"sent": True}
