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
    """Refresh every watchlist stock and record the run. One failing stock never stops the others."""
    run_id = run_id or begin_run(trigger)
    source = get_source()
    done, failed = 0, []
    used = set()
    try:
        with SessionLocal() as db:
            for stock in db.scalars(select(Stock).where(Stock.in_watchlist.is_(True))).all():
                try:
                    refresh_prices(db, stock, source)
                    used.add(source.name)
                    done += 1
                except SourceError as e:
                    db.rollback()
                    failed.append(stock.symbol)
                    log.warning("Update failed for %s: %s", stock.symbol, e)
        try:  # market indices come from Upstox only, so they need the token
            from app.config import get_settings
            if get_settings().upstox_analytics_token:
                from app.services.indices import refresh_indices
                from app.services.sources import UpstoxSource
                with SessionLocal() as idb:
                    refresh_indices(idb, UpstoxSource(get_settings().upstox_analytics_token))
        except Exception:
            log.exception("Index update failed")
        try:  # practice trades follow the new candles
            from app.services import paper
            with SessionLocal() as pdb:
                paper.update(pdb)
        except Exception:
            log.exception("Paper trade update failed")
        status = "failed" if done == 0 and failed else "partial" if failed else "ok"
    except Exception:
        log.exception("Price update crashed")
        status = "failed"
    with SessionLocal() as db:
        run = db.get(PipelineRun, run_id)
        run.finished_at, run.status, run.updated = datetime.now(timezone.utc), status, done
        run.failed, run.source = ",".join(failed)[:600], ",".join(sorted(used))
        db.commit()
    log.info("Price update (%s): %d ok, %d failed %s", trigger, done, len(failed), failed)
    try:  # tell you what is new (Telegram, if set up). After the run is recorded, so a failed update can be reported.
        from app.api import scanner
        from app.services import alerts
        with SessionLocal() as adb:
            alerts.notify(adb, scanner.today("IN", adb))
    except Exception:
        log.exception("Alerts failed")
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
