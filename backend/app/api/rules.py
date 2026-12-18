from fastapi import APIRouter, Depends

from app.api.deps import current_user
from app.config import get_settings
from app.services import screener

router = APIRouter(prefix="/rules", tags=["rules"], dependencies=[Depends(current_user)])


@router.get("")
def rules():
    """The values the app is really using right now. Read-only: they come from the backend settings file."""
    c, t = get_settings(), screener.T
    return {
        "active": [
            {"label": "Capital", "value": f"₹{c.capital:,.0f}", "note": "Used for position sizing", "env": "CAPITAL"},
            {"label": "Risk per trade", "value": f"{c.risk_per_trade_pct:g}%", "note": "Share of capital lost if the stop is hit", "env": "RISK_PER_TRADE_PCT"},
            {"label": "Max position size", "value": f"{c.max_position_pct:g}%", "note": "Share of capital in one stock", "env": "MAX_POSITION_PCT"},
            {"label": "Stop distance", "value": f"{c.atr_stop_multiple:g} × ATR", "note": "Below the last close, from the 14-day average true range", "env": "ATR_STOP_MULTIPLE"},
            {"label": "Min reward to risk", "value": f"{c.reward_risk:g} : 1", "note": "Default target is this multiple of the risk", "env": "REWARD_RISK"},
            {"label": "Trading charges", "value": f"{c.charges_pct:g}%", "note": "Estimated, included in the maximum loss", "env": "CHARGES_PCT"},
            {"label": "Above 52-week low", "value": f"{t['above_low_pct']:g}%", "note": "Minervini rule 6", "env": None},
            {"label": "Within 52-week high", "value": f"{t['within_high_pct']:g}%", "note": "Minervini rule 7", "env": None},
            {"label": "Min relative strength", "value": f"{t['rs_min']}", "note": "Minervini rule 8 (1–99 rank)", "env": None},
            {"label": "Nightly price update", "value": f"{c.nightly_update_time} IST", "note": "Weekdays" if c.nightly_update_enabled else "Switched off", "env": "NIGHTLY_UPDATE_TIME"},
            {"label": "Encrypted backups kept", "value": f"{c.backup_keep}" if c.backup_enabled else "off", "note": "Made after every price update", "env": "BACKUP_KEEP"},
            {"label": "Daily / weekly loss limit", "value": f"{c.max_daily_loss_pct:g}% / {c.max_weekly_loss_pct:g}%", "note": "Share of capital, from closed Journal trades", "env": "MAX_DAILY_LOSS_PCT"},
            {"label": "Max open positions", "value": f"{c.max_open_positions}", "note": "Journal trades not yet closed", "env": "MAX_OPEN_POSITIONS"},
            {"label": "Max money in positions", "value": f"{c.max_total_exposure_pct:g}%", "note": "Share of capital across open trades", "env": "MAX_TOTAL_EXPOSURE_PCT"},
            {"label": "News check", "value": "on" if c.news_enabled else "off", "note": "A caution flag from free headlines (Google News). Never changes a rule, setup or the risk card", "env": "NEWS_ENABLED"},
            {"label": "Telegram alerts", "value": "on" if (c.telegram_bot_token and c.telegram_chat_id) else "not set up", "note": "Create a bot with BotFather, then put TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in backend/.env and restart", "env": "TELEGRAM_BOT_TOKEN"},
        ],
        "planned": [
            {"label": "Holding period", "value": "5 trading days", "note": "Needs the prediction models"},
            {"label": "Min daily turnover", "value": "₹5 crore", "note": "Liquidity check in the validation stage"},
        ],
    }
