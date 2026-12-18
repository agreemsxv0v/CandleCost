"""Portfolio-wide limits, checked against the trades in your Journal (the real ones, not paper trades).

Per-trade risk is already capped by the risk card. These limits stop small mistakes from adding up:
  * a daily and a weekly loss cap (as a share of capital),
  * a cap on open positions and on total money in open positions,
  * a cooling-off after two losing trades in a row.
When a limit is hit the app says so in plain words on the Planner, the Today page and the Daily brief. It cannot stop you trading.
"""
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import JournalTrade
from app.services.scheduler import IST

WARN_AT = 0.8      # "close to the limit" at 80% of it


def today_ist() -> date:
    return datetime.now(IST).date()


def _status(used: float, limit: float) -> str:
    return "hit" if used >= limit else "warn" if used >= WARN_AT * limit else "ok"


def portfolio_state(db: Session, today: date | None = None) -> dict:
    cfg = get_settings()
    today = today or today_ist()
    week_start = today - timedelta(days=today.weekday())                 # Monday
    trades = db.scalars(select(JournalTrade)).all()
    open_t = [t for t in trades if t.exit_price is None]
    closed = [t for t in trades if t.exit_price is not None and t.exit_date]
    pnl = lambda ts: sum((t.exit_price - t.entry_price) * t.shares for t in ts)    # noqa: E731
    day_loss = max(0.0, -pnl([t for t in closed if t.exit_date == today]))
    week_loss = max(0.0, -pnl([t for t in closed if week_start <= t.exit_date <= today]))
    exposure = sum(t.shares * t.entry_price for t in open_t)
    open_risk = sum(t.shares * max(0.0, t.entry_price - t.stop) for t in open_t)
    recent = sorted(closed, key=lambda t: (t.exit_date, t.id), reverse=True)[:2]
    cooling = len(recent) == 2 and all(t.exit_price < t.entry_price for t in recent)
    cap = cfg.capital
    pct = lambda x: round(100 * x / cap, 2)                               # noqa: E731
    limits = [
        {"id": "daily_loss", "label": "Daily loss", "limit": f"{cfg.max_daily_loss_pct:g}% of capital", "used": f"{pct(day_loss)}%", "amount": round(day_loss),
         "ratio": round(pct(day_loss) / cfg.max_daily_loss_pct, 2), "status": _status(pct(day_loss), cfg.max_daily_loss_pct)},
        {"id": "weekly_loss", "label": "Weekly loss", "limit": f"{cfg.max_weekly_loss_pct:g}% of capital", "used": f"{pct(week_loss)}%", "amount": round(week_loss),
         "ratio": round(pct(week_loss) / cfg.max_weekly_loss_pct, 2), "status": _status(pct(week_loss), cfg.max_weekly_loss_pct)},
        {"id": "positions", "label": "Open positions", "limit": f"{cfg.max_open_positions}", "used": f"{len(open_t)}", "amount": len(open_t),
         "ratio": round(len(open_t) / cfg.max_open_positions, 2), "status": _status(len(open_t), cfg.max_open_positions)},
        {"id": "exposure", "label": "Money in open positions", "limit": f"{cfg.max_total_exposure_pct:g}% of capital", "used": f"{pct(exposure)}%", "amount": round(exposure),
         "ratio": round(pct(exposure) / cfg.max_total_exposure_pct, 2), "status": _status(pct(exposure), cfg.max_total_exposure_pct)},
    ]
    reasons = [f"{l['label']} limit reached (lost {l['used']}, limit {l['limit']})" for l in limits if l["status"] == "hit" and l["id"] in ("daily_loss", "weekly_loss")]
    if cooling:
        reasons.append("Cooling-off: your last two closed trades were both losses")
    return {"capital": cap, "limits": limits, "cooling_off": cooling, "open_risk": round(open_risk), "open_risk_pct": pct(open_risk),
            "blocked": bool(reasons), "reasons": reasons, "as_of": str(today)}


def trade_checks(db: Session, new_value: float) -> list[tuple[str, str, str]]:
    """(label, level, detail) lines for the Trade planner, about taking one more position worth `new_value` rupees."""
    cfg, st = get_settings(), portfolio_state(db)
    by = {l["id"]: l for l in st["limits"]}
    out = []
    n = by["positions"]["amount"]
    out.append(("Within your open-position limit", "ok" if n + 1 <= cfg.max_open_positions else "fail", f"{n} open now, limit {cfg.max_open_positions}"))
    after = (by["exposure"]["amount"] + new_value) / cfg.capital * 100
    out.append(("Total money in positions stays within the limit", "ok" if after <= cfg.max_total_exposure_pct else "fail",
                f"{after:.0f}% of capital after this trade (limit {cfg.max_total_exposure_pct:g}%)"))
    if st["blocked"]:
        out.append(("No loss limit or cooling-off is active", "fail", "; ".join(st["reasons"])))
    else:
        worst = max((by["daily_loss"]["ratio"], by["weekly_loss"]["ratio"]))
        out.append(("No loss limit or cooling-off is active", "warn" if worst >= WARN_AT else "ok",
                    f"Daily loss {by['daily_loss']['used']}, weekly {by['weekly_loss']['used']}"))
    return out
