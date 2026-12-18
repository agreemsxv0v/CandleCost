"""Alerts: things worth knowing, found from your data. Always shown in the app; also sent to Telegram if you set it up.

Nothing is stored in the database. Events are recomputed each time, and a small file remembers which ones were already sent,
so you get each message once. Events older than yesterday are shown in the app but never pushed, so switching Telegram on
does not flood you with history.
"""
import json
import logging
from datetime import date, timedelta
from pathlib import Path

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import JournalTrade, PaperTrade, PipelineRun, PriceDaily, Stock
from app.services import limits, paper

log = logging.getLogger("candlecost.alerts")
SENT_FILE = Path("data") / "alerts_sent.json"
NEAR_PCT = 1.5          # "close to the stop / target" means within this many percent of the latest close
STALE_DAYS = 4


def configured() -> bool:
    c = get_settings()
    return bool(c.telegram_bot_token and c.telegram_chat_id)


def _last_close(db: Session, symbol: str) -> float | None:
    st = db.scalar(select(Stock).where(Stock.symbol == symbol, Stock.exchange.in_(["NSE", "BSE"])))
    return db.scalar(select(PriceDaily.close).where(PriceDaily.stock_id == st.id).order_by(PriceDaily.date.desc()).limit(1)) if st else None


def _near(sym: str, last: float | None, stop: float | None, target: float | None) -> list[tuple[str, str, float]]:
    out = []
    if last and stop and 0 <= (last / stop - 1) * 100 <= NEAR_PCT:
        out.append(("stop", f"{sym} is close to its stop", round((last / stop - 1) * 100, 1)))
    if last and target and 0 <= (target / last - 1) * 100 <= NEAR_PCT:
        out.append(("target", f"{sym} is close to its target", round((target / last - 1) * 100, 1)))
    return out


def build_events(db: Session, today: date | None = None, scan_today: dict | None = None) -> list[dict]:
    today = today or limits.today_ist()
    ev: list[dict] = []

    def add(key, level, title, text, when):
        ev.append({"key": key, "level": level, "title": title, "text": text, "when": str(when)})

    # 1. paper trades that finished recently
    for t in db.scalars(select(PaperTrade).where(PaperTrade.status == "closed", PaperTrade.exit_date >= today - timedelta(days=3))).all():
        if t.exit_reason == "skipped" or t.r_multiple is None:
            continue
        word = {"target": "hit its target", "stop": "hit its stop", "time": "ended after 20 days"}[t.exit_reason]
        add(f"paper-close-{t.id}", "info" if t.r_multiple > 0 else "warn", f"Paper trade {t.symbol} {word}",
            f"{t.r_multiple:+.2f}R, about ₹{t.pnl:+,.0f}. Closed {t.exit_date}.", t.exit_date)

    # 2. open trades close to their stop or target (real trades from the Journal, and paper trades)
    for t in db.scalars(select(JournalTrade).where(JournalTrade.exit_price.is_(None))).all():
        last = _last_close(db, t.symbol)
        for kind, title, away in _near(t.symbol, last, t.stop, t.target):
            add(f"near-j{t.id}-{kind}-{today}", "warn" if kind == "stop" else "info", f"{title} (Journal)", f"{away}% away from the latest close of {last}.", today)
    for t in db.scalars(select(PaperTrade).where(PaperTrade.status == "open")).all():
        last = _last_close(db, t.symbol)
        for kind, title, away in _near(t.symbol, last, t.stop, t.target):
            add(f"near-p{t.id}-{kind}-{today}", "info", f"{title} (paper)", f"{away}% away from the latest close of {last}.", today)

    # 3. portfolio limits
    st = limits.portfolio_state(db, today)
    if st["blocked"]:
        add(f"limit-block-{today}", "critical", "Pause trading today", "; ".join(st["reasons"]) + ".", today)
    else:
        for l in st["limits"]:
            if l["status"] == "warn":
                add(f"limit-warn-{l['id']}-{today}", "warn", f"{l['label']} is close to its limit", f"{l['used']} of {l['limit']}.", today)

    # 4. new buy setups (India)
    if scan_today is not None and scan_today.get("as_of"):
        for r in scan_today.get("setups", []):
            add(f"setup-{r['symbol']}-{scan_today['as_of']}", "info", f"Buy setup: {r['symbol']}", f"{r['setup']['label']}. Check the risk card before acting.", scan_today["as_of"])

    # 4b. negative headlines on stocks you hold or could buy (a flag only)
    from app.services import news
    held = [t.symbol for t in db.scalars(select(JournalTrade).where(JournalTrade.exit_price.is_(None))).all()] + \
           [t.symbol for t in db.scalars(select(PaperTrade).where(PaperTrade.status == "open")).all()] + \
           ([r["symbol"] for r in scan_today.get("setups", [])] if scan_today else [])
    for sym, f in news.flags_for(list(dict.fromkeys(held))).items():
        if f and f["flag"] == "caution":
            add(f"news-{sym}-{today}", "warn", f"Negative news: {sym}", ("; ".join(f["top"]) or "Several negative headlines")[:180] + " (a flag, not a prediction)", today)

    # 4c. long-term weekly track (Friday to Sunday only, once per week, so a half-finished week cannot cause noise)
    if today.weekday() >= 4:
        from app.services import longterm
        lt = longterm.summary(db)
        week = today.isocalendar()[:2]
        wk = f"{week[0]}w{week[1]}"
        rows = {r["symbol"]: r for r in lt["rows"]}
        for t in db.scalars(select(JournalTrade).where(JournalTrade.exit_price.is_(None))).all():
            r = rows.get(t.symbol)
            if r and r["price"] < r["ma30"]:
                add(f"lt-below-{t.symbol}-{wk}", "warn", f"Long-term check: {t.symbol} is below its 30-week average",
                    f"Price {r['price']} against {r['ma30']}. If this is a long-term holding, this is the weekly review point.", today)
        fresh = [r["symbol"] for r in lt["rows"] if r["candidate"] and r["weeks_in_stage"] <= 1]
        if fresh:
            add(f"lt-new-{wk}", "info", "New long-term candidates this week", ", ".join(fresh[:6]) + ". A trend flag, not a prediction: read the business first.", today)

    # 5. data health
    from app.services import pipeline
    last = pipeline.last_result()
    run = db.scalar(select(PipelineRun).order_by(PipelineRun.id.desc()).limit(1))
    if run and run.status in ("failed", "partial") and not (last and last["run_id"] == run.id):   # the daily check above already covers this run
        add(f"data-run-{run.id}", "warn", "Last price update had problems", f"Status: {run.status}." + (f" Failed: {run.failed[:80]}" if run.failed else ""), today)
    newest = db.scalar(select(func.max(PriceDaily.date)))
    from app.services import backup
    if last:
        covered = " ".join(last["gate"]["reasons"])             # the gate message already names these, so do not say it twice
        for st in last["stages"]:
            if st["status"] == "failed" and st["key"] != "final" and f"{st['name']}:" not in covered:
                add(f"stage-{last['run_id']}-{st['key']}", "warn", f"Daily check failed: {st['name']}", st["detail"][:160], today)
        if last["gate"]["blocked"]:
            add(f"gate-{last['run_id']}", "critical", "Buy ideas hidden: data check failed", "; ".join(last["gate"]["reasons"])[:200], today)
    fr = pipeline.freshness(db)
    if fr["stale"]:
        add(f"stale-{today}", "critical", "Prices are out of date", f"Newest price is {fr['newest']}, {fr['behind']} trading days behind. Buy ideas are hidden until it is fixed.", today)
    bk = backup.last_status()
    if bk and not bk.get("ok"):
        add(f"backup-{bk.get('file')}", "critical", "Backup could not be restored", "The newest backup failed its restore test. Check DATA_ENCRYPTION_KEY and the disk.", today)
    elif bk and bk.get("copy_error"):
        add(f"backup-copy-{bk.get('file')}", "warn", "Backup copy failed", "The off-machine copy of your backup could not be written. Check BACKUP_COPY_DIR.", today)
    order = {"critical": 0, "warn": 1, "info": 2}
    ev.sort(key=lambda e: (order[e["level"]], e["when"]), reverse=False)
    return ev


def _sent() -> dict:
    try:
        return json.loads(SENT_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _remember(sent: dict, today: date) -> None:
    keep = {k: v for k, v in sent.items() if v >= str(today - timedelta(days=30))}
    SENT_FILE.parent.mkdir(parents=True, exist_ok=True)
    SENT_FILE.write_text(json.dumps(keep), encoding="utf-8")


def send_telegram(text: str) -> bool:
    c = get_settings()
    if not configured():
        return False
    try:
        r = httpx.post(f"https://api.telegram.org/bot{c.telegram_bot_token}/sendMessage",
                       json={"chat_id": c.telegram_chat_id, "text": text, "disable_web_page_preview": True}, timeout=10)
        if r.status_code != 200:
            log.warning("Telegram refused the message (HTTP %s)", r.status_code)
        return r.status_code == 200
    except httpx.HTTPError as e:
        log.warning("Telegram send failed: %s", type(e).__name__)      # never log the exception text: it contains the URL with the token
        return False


def notify(db: Session, scan_today: dict | None = None, today: date | None = None) -> dict:
    """Send each new, recent event once. Safe to call after every update."""
    today = today or limits.today_ist()
    if not configured():
        return {"configured": False, "sent": 0}
    sent = _sent()
    new = [e for e in build_events(db, today, scan_today) if e["key"] not in sent and e["when"] >= str(today - timedelta(days=1))]
    if not new:
        return {"configured": True, "sent": 0}
    icon = {"critical": "🛑", "warn": "⚠️", "info": "ℹ️"}
    if len(new) == 1:
        e = new[0]; text = f"{icon[e['level']]} CandleCost\n{e['title']}\n{e['text']}"
    else:                                                       # one message, not a burst: most serious first
        text = f"CandleCost: {len(new)} things to know\n\n" + "\n\n".join(f"{icon[e['level']]} {e['title']}\n{e['text']}" for e in new)
    if not send_telegram(text[:4000]):                         # Telegram's limit is 4096 characters
        return {"configured": True, "sent": 0}
    for e in new:
        sent[e["key"]] = str(today)
    _remember(sent, today)
    return {"configured": True, "sent": len(new)}
