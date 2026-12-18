from datetime import datetime, time, timedelta, timezone

import pandas as pd
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.scanner import build_scan
from app.config import get_settings
from app.db.models import PipelineRun, PriceDaily, Stock
from app.db.session import get_db
from app.services import pipeline as daily, scheduler
from app.timeutil import utc_iso
from app.services.validation import clean_candles

router = APIRouter(prefix="/pipeline", tags=["pipeline"], dependencies=[Depends(current_user)])

# Only the stages that really exist. The rest of the proposal's nine arrive with later phases.
STAGES = ["Data", "Validation", "Rules", "Risk"]
STALE_RUN = timedelta(minutes=30)


def _run_out(r: PipelineRun) -> dict:
    status = r.status
    if status == "running" and datetime.now(timezone.utc) - r.started_at.replace(tzinfo=timezone.utc) > STALE_RUN:
        status = "interrupted"
    dur = (r.finished_at - r.started_at).total_seconds() if r.finished_at else None
    return {"id": r.id, "trigger": r.trigger, "started_at": utc_iso(r.started_at), "duration_s": round(dur) if dur is not None else None,
            "status": status, "updated": r.updated, "failed": [x for x in r.failed.split(",") if x], "source": r.source}


def _daily(db: Session) -> dict:
    """The nine-stage daily pipeline: result of the last run, and whether buy ideas are currently allowed."""
    last = daily.last_result()
    return {"stages": last["stages"] if last else [], "run_id": last["run_id"] if last else None,
            "finished_at": last["finished_at"] if last else None, "gate": daily.gate(db),
            "all": [{"key": k, "name": n} for k, n in daily.STAGES]}


@router.get("")
def health(db: Session = Depends(get_db)):
    cfg = get_settings()
    scan = {r["symbol"] + r["exchange"]: r for r in build_scan(db, "ALL")}
    stocks = db.scalars(select(Stock).where(Stock.in_watchlist.is_(True)).order_by(Stock.symbol)).all()
    last = dict(db.execute(select(PriceDaily.stock_id, func.max(PriceDaily.date)).group_by(PriceDaily.stock_id)).all())
    ref = max(last.values()) if last else None

    grid = []
    for s in stocks:
        row, notes = [], []
        # 1 Data: is the newest candle as recent as the rest of the watchlist?
        d = last.get(s.id)
        lag = (ref - d).days if d and ref else None
        data = "fail" if d is None or lag > 3 else "degraded" if lag > 0 else "pass"
        row.append(data); notes.append("no prices" if d is None else f"latest {d}" + (f", {lag} day(s) behind" if lag else ""))
        # 2 Validation: re-check the stored candles
        issues: list[str] = []
        if d is not None:
            rows = db.execute(select(PriceDaily.date, PriceDaily.open, PriceDaily.high, PriceDaily.low, PriceDaily.close, PriceDaily.volume).where(PriceDaily.stock_id == s.id)).all()
            _, issues = clean_candles(pd.DataFrame(rows, columns=["date", "open", "high", "low", "close", "volume"]))
        row.append("skip" if d is None else "degraded" if issues else "pass"); notes.append("; ".join(issues) or "clean")
        # 3 Rules and 4 Risk come from the same scan the Scanner page uses
        sc = scan.get(s.symbol + s.exchange)
        v = sc["verdict"] if sc else "No data"
        row.append({"Pass": "pass", "Watch": "degraded", "Fail": "fail"}.get(v, "skip")); notes.append(f"{v}" + (f" ({sc['met']}/{sc['total']} rules)" if sc and sc["rules"] else ""))
        risk = sc.get("risk") if sc else None
        row.append("skip" if risk is None else "pass" if risk["affordable"] else "degraded"); notes.append("US: not sized" if s.exchange == "US" else "not enough history" if risk is None else "sized" if risk["affordable"] else "too expensive for one share")
        # A stock stops at its first failed stage.
        for i in range(len(row)):
            if row[i] == "fail":
                row[i + 1:] = ["skip"] * (len(row) - i - 1)
                notes[i + 1:] = ["not reached: an earlier stage failed"] * (len(row) - i - 1)
                break
        grid.append({"symbol": s.symbol, "exchange": s.exchange, "row": row, "notes": notes})

    by_source = db.execute(select(PriceDaily.source, func.count(), func.max(PriceDaily.date)).group_by(PriceDaily.source)).all()
    runs = db.scalars(select(PipelineRun).order_by(PipelineRun.id.desc()).limit(10)).all()
    nxt = scheduler.next_run(datetime.now(scheduler.IST), time.fromisoformat(cfg.nightly_update_time))
    out_runs = [_run_out(r) for r in runs]
    return {
        "stages": STAGES, "grid": grid, "as_of": str(ref) if ref else None,
        "sources": [{"name": n, "candles": c, "latest": str(m)} for n, c, m in by_source],
        "upstox_configured": bool(cfg.upstox_analytics_token),
        "jobs": [{"name": "Nightly price update", "when": f"Weekdays {cfg.nightly_update_time} IST", "enabled": cfg.nightly_update_enabled,
                  "next": nxt.isoformat() if cfg.nightly_update_enabled else None}],
        "daily": _daily(db), "runs": out_runs, "running": any(r["status"] == "running" for r in out_runs),
    }


@router.post("/run", status_code=202)
def run_now(bg: BackgroundTasks, db: Session = Depends(get_db)):
    """Start a price update for the whole watchlist in the background."""
    current = db.scalar(select(PipelineRun).where(PipelineRun.status == "running").order_by(PipelineRun.id.desc()).limit(1))
    if current and datetime.now(timezone.utc) - current.started_at.replace(tzinfo=timezone.utc) <= STALE_RUN:
        raise HTTPException(409, "An update is already running.")
    run_id = scheduler.begin_run("manual")
    bg.add_task(scheduler.update_all, "manual", run_id)
    return {"run_id": run_id}


@router.get("/status")
def status(db: Session = Depends(get_db)):
    """Small, fast summary for the sidebar."""
    cfg = get_settings()
    run = db.scalar(select(PipelineRun).order_by(PipelineRun.id.desc()).limit(1))
    nxt = scheduler.next_run(datetime.now(scheduler.IST), time.fromisoformat(cfg.nightly_update_time))
    latest = db.scalar(select(func.max(PriceDaily.date)))
    out = _run_out(run) if run else None
    return {"status": out["status"] if out else "none", "started_at": out["started_at"] if out else None,
            "next": nxt.isoformat() if cfg.nightly_update_enabled else None, "as_of": str(latest) if latest else None}
