"""The nine-stage daily pipeline, run after the market closes.

Every stage records a result (ok / degraded / failed / skipped), how many attempts it took, how long it took and a one-line reason.
A stage that raises is retried (PIPELINE_RETRIES attempts, PIPELINE_RETRY_DELAY_S apart) before it is marked failed.
Stage 9, the final check, decides whether today's buy ideas may be shown: if prices are stale, or an essential stage failed,
the ideas are hidden and the reason is shown instead. Never a silent wrong answer.
"""
import json
import logging
import time as _time
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import PipelineRun, PriceDaily, Stock
from app.db.session import SessionLocal
from app.services.prices import refresh_prices
from app.services.sources import SourceError, get_source
from app.services.validation import clean_candles

log = logging.getLogger("candlecast.pipeline")
STATE_FILE = Path("data") / "pipeline_state.json"
KEEP_RUNS = 30
MIN_UPDATED = 0.8            # at least this share of the watchlist must have fresh prices
MAX_BAD_SHARE = 0.25         # more than this share of stocks with data problems fails validation
STALE_SESSIONS = 2           # prices this many weekdays behind = stale (2, so a single market holiday does not raise it)

STAGES = [("data", "Data"), ("validation", "Validation"), ("rules", "Rules"), ("risk", "Risk"), ("setups", "Setups"),
          ("news", "News"), ("models", "Models"), ("limits", "Limits"), ("final", "Final check")]
ESSENTIAL = ("data", "validation", "rules")      # if one of these fails the buy ideas are hidden


# ---------- freshness ----------
def weekdays_between(a: date, b: date) -> int:
    """Weekdays after `a` up to and including `b` (0 when a >= b)."""
    n, d = 0, a
    while d < b:
        d += timedelta(days=1)
        n += d.weekday() < 5
    return n


def freshness(db: Session, now: datetime | None = None) -> dict:
    """How far behind the newest stored price is, in weekdays, compared with the last scheduled update."""
    from app.services.scheduler import IST, last_due
    cfg = get_settings()
    now = now or datetime.now(IST)
    newest = db.scalar(select(func.max(PriceDaily.date)))
    expected = last_due(now, time.fromisoformat(cfg.nightly_update_time)).date()
    behind = weekdays_between(newest, expected) if newest else None
    return {"newest": str(newest) if newest else None, "expected": str(expected), "behind": behind,
            "stale": newest is not None and behind is not None and behind >= STALE_SESSIONS}


# ---------- saved results ----------
def _load() -> list[dict]:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8")).get("runs", [])
    except (OSError, ValueError):
        return []


def _save(runs: list[dict]) -> None:
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = STATE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"runs": runs[-KEEP_RUNS:]}), encoding="utf-8")
        tmp.replace(STATE_FILE)
    except OSError:
        log.warning("Could not save the pipeline results")


def last_result() -> dict | None:
    runs = _load()
    return runs[-1] if runs else None


def run_stages(run_id: int) -> list[dict]:
    for r in reversed(_load()):
        if r["run_id"] == run_id:
            return r["stages"]
    return []


def gate(db: Session, now: datetime | None = None) -> dict:
    """May today's buy ideas be shown? Combines the last run's final check with a live freshness check."""
    reasons: list[str] = []
    fr = freshness(db, now)
    if fr["stale"]:
        reasons.append(f"Prices are {fr['behind']} trading days old (newest {fr['newest']})")
    last = last_result()
    if last and last.get("gate", {}).get("blocked"):
        reasons += [r for r in last["gate"]["reasons"] if r not in reasons and not r.startswith("Prices are")]
    return {"blocked": bool(reasons), "reasons": reasons, "freshness": fr, "checked_run": last["run_id"] if last else None}


# ---------- stages ----------
def _sleep(seconds: float) -> None:
    if seconds > 0:
        _time.sleep(seconds)


def stage_data(ctx: dict) -> tuple[str, str]:
    """Prices for every watchlist stock (failed ones are retried), then the market indices."""
    cfg = get_settings()
    source = get_source()
    with SessionLocal() as db:
        symbols = [(s.id, s.symbol) for s in db.scalars(select(Stock).where(Stock.in_watchlist.is_(True))).all()]
    pending, done, used, attempts = list(symbols), 0, set(), 0
    for attempts in range(1, max(1, cfg.pipeline_retries) + 1):
        still = []
        with SessionLocal() as db:
            for sid, sym in pending:
                stock = db.get(Stock, sid)
                try:
                    refresh_prices(db, stock, source)
                    used.add(source.name); done += 1
                except SourceError as e:
                    db.rollback(); still.append((sid, sym))
                    log.warning("Update failed for %s (attempt %d): %s", sym, attempts, e)
        pending = still
        if not pending:
            break
        if attempts < cfg.pipeline_retries:
            _sleep(cfg.pipeline_retry_delay_s)
    ctx["done"], ctx["failed"], ctx["used"], ctx["attempts"] = done, [s for _, s in pending], used, attempts
    notes = []
    if cfg.upstox_analytics_token:                       # indices come from Upstox only
        from app.services.indices import refresh_indices
        from app.services.sources import UpstoxSource
        for k in range(1, max(1, cfg.pipeline_retries) + 1):
            try:
                with SessionLocal() as idb:
                    refresh_indices(idb, UpstoxSource(cfg.upstox_analytics_token))
                break
            except Exception as e:
                log.warning("Index update failed (attempt %d): %s", k, type(e).__name__)
                if k == cfg.pipeline_retries:
                    notes.append("market indices not updated")
                else:
                    _sleep(cfg.pipeline_retry_delay_s)
    total = len(symbols)
    share = done / total if total else 1.0
    failed = ctx["failed"]
    detail = f"{done} of {total} stocks updated" + (f"; failed: {', '.join(failed[:8])}" if failed else "") + ("; " + "; ".join(notes) if notes else "")
    if total and share < MIN_UPDATED:
        return "failed", detail
    return ("degraded" if failed or notes else "ok"), detail


def stage_validation(ctx: dict) -> tuple[str, str]:
    """Re-check the newest year of stored candles for every stock."""
    bad = {}
    with SessionLocal() as db:
        stocks = db.scalars(select(Stock).where(Stock.in_watchlist.is_(True))).all()
        for s in stocks:
            rows = db.execute(select(PriceDaily.date, PriceDaily.open, PriceDaily.high, PriceDaily.low, PriceDaily.close, PriceDaily.volume)
                              .where(PriceDaily.stock_id == s.id).order_by(PriceDaily.date.desc()).limit(260)).all()
            if not rows:
                continue
            _, issues = clean_candles(pd.DataFrame(rows[::-1], columns=["date", "open", "high", "low", "close", "volume"]))   # oldest first
            if issues:
                bad[s.symbol] = issues
    ctx["bad"] = bad
    if not bad:
        return "ok", f"{len(stocks)} stocks, candles clean"
    detail = f"{len(bad)} stock(s) with data problems: " + ", ".join(list(bad)[:6])
    return ("failed" if len(bad) / max(1, len(stocks)) > MAX_BAD_SHARE else "degraded"), detail


def stage_rules(ctx: dict) -> tuple[str, str]:
    from app.api.scanner import build_scan
    with SessionLocal() as db:
        rows = build_scan(db, "ALL")
    ctx["scan"] = rows
    judged = [r for r in rows if r["verdict"] != "No data"]
    if rows and not judged:
        return "failed", "no stock has enough history to judge"
    n = lambda v: sum(r["verdict"] == v for r in judged)    # noqa: E731
    return "ok", f"{len(judged)} judged: {n('Pass')} pass, {n('Watch')} watch, {n('Fail')} fail"


def stage_risk(ctx: dict) -> tuple[str, str]:
    passes = [r for r in ctx.get("scan", []) if r["verdict"] == "Pass" and r["exchange"] != "US"]
    sized = [r for r in passes if r.get("risk")]
    if passes and not sized:
        return "failed", "passing stocks could not be sized"
    cant = [r["symbol"] for r in sized if not r["risk"]["affordable"]]
    return ("degraded" if cant else "ok"), f"{len(sized)} of {len(passes)} passing stocks sized" + (f"; too expensive: {', '.join(cant)}" if cant else "")


def stage_setups(ctx: dict) -> tuple[str, str]:
    from app.api import scanner
    from app.services import paper
    with SessionLocal() as db:
        today = scanner.today("IN", db)
        ctx["today"] = today
        paper.update(db)                                  # practice trades follow the new candles
    return "ok", f"{len(today['setups'])} buy setup(s); paper trades updated"


def stage_news(ctx: dict) -> tuple[str, str]:
    """Headlines for stocks that pass, nearly pass, or are in a trade. A flag only: never blocks the gate, never changes a rule."""
    cfg = get_settings()
    if not cfg.news_enabled:
        return "skipped", "news check is switched off (NEWS_ENABLED=false)"
    from app.services import news
    with SessionLocal() as db:
        syms = news.watch_symbols(db, ctx.get("scan"))
        r = news.refresh(db, syms, hours=cfg.news_cache_hours)
    flags = news.flags_for(syms)
    cautions = [s for s, f in flags.items() if f and f["flag"] == "caution"]
    detail = f"{len(syms)} stock(s) checked" + (f"; caution: {', '.join(cautions[:6])}" if cautions else "; no caution flags")
    if r["failed"]:
        detail += f"; could not fetch: {', '.join(r['failed'][:5])}"
        return "degraded", detail
    return "ok", detail


def stage_models(ctx: dict) -> tuple[str, str]:
    try:
        from app.services import ml
    except ImportError:
        return "skipped", "prediction model not installed"
    if ctx.get("stage_status", {}).get("data") == "failed":
        return "skipped", "not run: the price update failed"
    with SessionLocal() as db:
        r = ml.run_all(db)
    if "error" in r:
        return "failed", r["error"]
    return "ok", f"{r.get('logged', 0)} prediction(s) logged, {r.get('resolved', 0)} scored"


def stage_limits(ctx: dict) -> tuple[str, str]:
    from app.services import limits
    with SessionLocal() as db:
        st = limits.portfolio_state(db)
    ctx["limits"] = st
    return ("degraded", "; ".join(st["reasons"])) if st["blocked"] else ("ok", "all portfolio limits clear")


def stage_final(ctx: dict) -> tuple[str, str]:
    """The gate. Essential stages must not have failed and the prices must be fresh."""
    reasons = []
    for key, name in STAGES:
        if key in ESSENTIAL and ctx["stage_status"].get(key) == "failed":
            reasons.append(f"{name}: {ctx['stage_detail'][key]}")
    with SessionLocal() as db:
        fr = freshness(db)
    if fr["stale"]:
        reasons.append(f"Prices are {fr['behind']} trading days old (newest {fr['newest']})")
    for key in ("risk", "setups"):                         # these only fail through bugs, but a failure means numbers cannot be trusted
        if ctx["stage_status"].get(key) == "failed":
            reasons.append(f"{dict(STAGES)[key]}: {ctx['stage_detail'][key]}")
    ctx["gate"] = {"blocked": bool(reasons), "reasons": reasons}
    return ("failed", "; ".join(reasons)) if reasons else ("ok", "data fresh and all essential stages passed: buy ideas may be shown")


RUNNERS = {"data": stage_data, "validation": stage_validation, "rules": stage_rules, "risk": stage_risk, "setups": stage_setups,
           "news": stage_news, "models": stage_models, "limits": stage_limits, "final": stage_final}


def _run_stage(key: str, ctx: dict) -> dict:
    cfg = get_settings()
    name = dict(STAGES)[key]
    t0, status, detail, attempts = _time.monotonic(), "failed", "", 0
    # The data stage retries its own failed stocks; the others are retried here when they raise.
    tries = 1 if key == "data" else max(1, cfg.pipeline_retries)
    for attempts in range(1, tries + 1):
        try:
            status, detail = RUNNERS[key](ctx)
            if key == "data":
                attempts = ctx.get("attempts", 1)
            break
        except Exception as e:
            status, detail = "failed", f"{type(e).__name__} after {attempts} attempt(s)"
            log.exception("Stage %s crashed (attempt %d)", key, attempts)
            if attempts < tries:
                _sleep(cfg.pipeline_retry_delay_s)
    return {"key": key, "name": name, "status": status, "detail": detail[:300], "attempts": attempts, "seconds": round(_time.monotonic() - t0, 1)}


def run(run_id: int, trigger: str = "nightly") -> dict:
    """Run the nine stages in order, save the result, and return it. One failing stage never stops the others."""
    ctx: dict = {"stage_status": {}, "stage_detail": {}}
    started = datetime.now(timezone.utc)
    results = []
    for key, _ in STAGES:
        r = _run_stage(key, ctx)
        ctx["stage_status"][key], ctx["stage_detail"][key] = r["status"], r["detail"]
        results.append(r)
        log.info("Stage %s: %s (%s)", key, r["status"], r["detail"])
    record = {"run_id": run_id, "trigger": trigger, "started_at": started.isoformat(), "finished_at": datetime.now(timezone.utc).isoformat(),
              "stages": results, "gate": ctx.get("gate", {"blocked": True, "reasons": ["Final check did not run"]})}
    _save(_load() + [record])
    record["ctx"] = {"done": ctx.get("done", 0), "failed": ctx.get("failed", []), "used": ctx.get("used", set()), "today": ctx.get("today")}
    return record
