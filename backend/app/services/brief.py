"""The daily brief: one screen answering "what do I need to know today?"."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api import scanner
from app.db.models import JournalTrade, PaperTrade, PipelineRun, PriceDaily
from app.services import alerts, indices, limits, longterm, news, paper
from app.services.alerts import _last_close


def _open_row(source: str, sym: str, entry: float, stop: float | None, target: float | None, shares: int | None, last: float | None) -> dict:
    risk = (entry - stop) if stop else None
    return {"source": source, "symbol": sym, "entry": entry, "stop": stop, "target": target, "last": last,
            "r": round((last - entry) / risk, 2) if last and risk and risk > 0 else None,
            "to_stop_pct": round((last / stop - 1) * 100, 1) if last and stop else None,
            "to_target_pct": round((target / last - 1) * 100, 1) if last and target else None,
            "pnl": round((last - entry) * shares) if last and shares else None}


def build(db: Session) -> dict:
    today = limits.today_ist()
    scan = scanner.today("IN", db)
    idx = {i["symbol"]: i for i in indices.index_summary(db)}
    run = db.scalar(select(PipelineRun).order_by(PipelineRun.id.desc()).limit(1))
    newest = db.scalar(select(PriceDaily.date).order_by(PriceDaily.date.desc()).limit(1))
    j_open = [_open_row("Journal", t.symbol, t.entry_price, t.stop, t.target, t.shares, _last_close(db, t.symbol))
              for t in db.scalars(select(JournalTrade).where(JournalTrade.exit_price.is_(None))).all()]
    p_open = [_open_row("Paper", t.symbol, t.entry_price, t.stop, t.target, t.shares, _last_close(db, t.symbol))
              for t in db.scalars(select(PaperTrade).where(PaperTrade.status == "open")).all()]
    recent = db.scalars(select(PaperTrade).where(PaperTrade.status == "closed", PaperTrade.exit_date >= today - timedelta(days=7)).order_by(PaperTrade.exit_date.desc())).all()
    closed_all = db.scalars(select(PaperTrade).where(PaperTrade.status == "closed")).all()
    pending = db.scalars(select(PaperTrade).where(PaperTrade.status == "pending")).all()
    n = idx.get("NIFTY50"); v = idx.get("INDIAVIX")
    lt = longterm.summary(db)
    nf = news.flags_for([r["symbol"] for r in scan["setups"]] + [t["symbol"] for t in j_open + p_open])
    for t in j_open + p_open:
        t["news"] = nf.get(t["symbol"])
    return {
        "today": str(today), "prices_as_of": str(newest) if newest else None,
        "data": {"last_run_status": run.status if run else None, "last_run_failed": run.failed if run else "", "stale": scan["gate"]["freshness"]["stale"]},
        "market": {"mood": scan["breadth"]["mood"], "above50": scan["breadth"]["above50"], "above200": scan["breadth"]["above200"],
                   "nifty": {"value": n["value"], "change_pct": n["change_pct"], "above50": n["above50"], "above200": n["above200"], "from_high_pct": n["from_high_pct"]} if n else None,
                   "vix": {"value": v["value"], "change_pct": v["change_pct"]} if v else None},
        "gate": scan["gate"],
        "longterm": {k: lt[k] for k in ("as_of", "candidates", "counts", "nifty")},
        "setups": [{"symbol": r["symbol"], "label": r["setup"]["label"], "risk": r["risk"], "price": r["price"], "news": nf.get(r["symbol"])} for r in scan["setups"]],
        "passes": [r["symbol"] for r in scan["passes"]],
        "limits": limits.portfolio_state(db),
        "open_trades": j_open + p_open,
        "paper": {"pending": [t.symbol for t in pending], "recent": [{"symbol": t.symbol, "reason": t.exit_reason, "r": t.r_multiple, "pnl": t.pnl, "date": str(t.exit_date)}
                                                                      for t in recent if t.exit_reason != "skipped"], "summary": paper.summary(closed_all)},
        "alerts": alerts.build_events(db, today, scan), "telegram": alerts.configured(),
    }
