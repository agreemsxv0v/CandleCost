"""Nightly price update: runs once each weekday after the NSE close (3:30 PM IST)."""
import asyncio
import logging
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import select

from app.db.models import PipelineRun, Stock
from app.db.session import SessionLocal
from app.services.backup import make_backup
from app.services.prices import refresh_prices
from app.services.sources import SourceError, get_source

log = logging.getLogger("candlecast.scheduler")
IST = timezone(timedelta(hours=5, minutes=30))  # fixed offset: India has no daylight saving


def next_run(now: datetime, at: time) -> datetime:
    """Next weekday occurrence of `at` (IST) strictly after `now`."""
    now = now.astimezone(IST)
    run = now.replace(hour=at.hour, minute=at.minute, second=0, microsecond=0)
    if run <= now:
        run += timedelta(days=1)
    while run.weekday() >= 5:  # skip Sat/Sun
        run += timedelta(days=1)
    return run


def last_due(now: datetime, at: time) -> datetime:
    """The most recent scheduled update time (a weekday at `at`, IST) that is not after `now`."""
    now = now.astimezone(IST)
    run = now.replace(hour=at.hour, minute=at.minute, second=0, microsecond=0)
    if run > now:
        run -= timedelta(days=1)
    while run.weekday() >= 5:
        run -= timedelta(days=1)
    return run


def missed_update(now: datetime, at: time) -> bool:
    """True when the machine was off or asleep at update time and no run has happened since."""
    due = last_due(now, at)
    with SessionLocal() as db:
        latest = db.scalar(select(PipelineRun.started_at).order_by(PipelineRun.started_at.desc()).limit(1))
    if latest is None:
        return False                                     # brand new install: nothing to catch up on
    if latest.tzinfo is None:
        latest = latest.replace(tzinfo=timezone.utc)
    return latest < due


def begin_run(trigger: str) -> int:
    with SessionLocal() as db:
        run = PipelineRun(trigger=trigger)
        db.add(run)
        db.commit()
        return run.id


def update_all(trigger: str = "nightly", run_id: int | None = None) -> dict:
    """Run the nine-stage pipeline (prices first), record the run, then send alerts and make the backup."""
    from app.services import pipeline
    run_id = run_id or begin_run(trigger)
    done, failed, used = 0, [], set()
    try:
        result = pipeline.run(run_id, trigger)
        ctx = result["ctx"]
        done, failed, used = ctx["done"], ctx["failed"], ctx["used"]
        data_failed = result["stages"][0]["status"] == "failed"
        status = "failed" if (done == 0 and failed) else "partial" if (failed or data_failed) else "ok"
        scan_today = ctx.get("today")
    except Exception:
        log.exception("Price update crashed")
        status, scan_today = "failed", None
    with SessionLocal() as db:
        run = db.get(PipelineRun, run_id)
        run.finished_at, run.status, run.updated = datetime.now(timezone.utc), status, done
        run.failed, run.source = ",".join(failed)[:600], ",".join(sorted(used))
        db.commit()
    log.info("Price update (%s): %d ok, %d failed %s", trigger, done, len(failed), failed)
    try:  # tell you what is new (Telegram, if set up). After the run is recorded, so a failed update can be reported.
        from app.services import alerts
        with SessionLocal() as adb:
            alerts.notify(adb, scan_today)
    except Exception:
        log.exception("Alerts failed")
    try:  # about once a week: the business numbers behind the long-term track
        from app.config import get_settings
        from app.services import longterm
        if get_settings().fundamentals_enabled and longterm.fundamentals_due():
            with SessionLocal() as fdb:
                longterm.refresh_fundamentals(fdb)
    except Exception:
        log.exception("Fundamentals refresh failed")
    try:  # a market-wide news scan for stocks you do not watch yet (at most twice a day)
        from app.config import get_settings
        from app.services import discover
        if get_settings().discover_enabled:
            for market in ("IN", "US"):
                try:
                    if discover.is_due(market=market):
                        with SessionLocal() as ddb:
                            discover.scan(ddb, market=market)
                except Exception:
                    log.exception("Discover scan failed (%s)", market)
    except Exception:
        log.exception("Discover scan failed")
    try:
        make_backup()  # encrypted copy of the database after every update
    except Exception:
        log.exception("Backup failed")
    return {"updated": done, "failed": failed}


async def run_forever(at: time) -> None:
    if missed_update(datetime.now(IST), at):
        log.warning("The scheduled update was missed (machine off or asleep). Running it now.")
        try:
            await asyncio.to_thread(update_all, "catch-up")
        except Exception:
            log.exception("Catch-up update crashed")
    while True:
        run = next_run(datetime.now(IST), at)
        log.info("Next price update at %s", run.isoformat())
        await asyncio.sleep(max(1, (run - datetime.now(IST)).total_seconds()))
        try:
            await asyncio.to_thread(update_all)
        except Exception:
            log.exception("Nightly update crashed; will retry next day")


async def watchdog_forever(every_minutes: int = 60) -> None:
    """Staleness alarm. Independent of the nightly job, so it still fires if that job never runs (crash, machine off, source dead)."""
    from app.services import alerts, pipeline
    while True:
        await asyncio.sleep(every_minutes * 60)
        try:
            with SessionLocal() as db:
                if pipeline.freshness(db)["stale"]:
                    alerts.notify(db, None)
        except Exception:
            log.exception("Watchdog check failed")
