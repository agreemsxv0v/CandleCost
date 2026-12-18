from datetime import date, datetime

import pytest
from app.db.models import PipelineRun
from app.db.session import SessionLocal
from app.services import alerts, pipeline, scheduler
from app.services.scheduler import IST
from app.services.sources import SourceError
from tests.conftest import FakeSource

FRI_EVENING = datetime(2026, 12, 18, 18, 0, tzinfo=IST)


@pytest.fixture(autouse=True)
def quick_models(monkeypatch):
    monkeypatch.setitem(pipeline.RUNNERS, "models", lambda ctx: ("skipped", "not run in this test"))


@pytest.fixture
def stocks(authed):
    for sym in ("TCS", "INFY", "WIPRO", "HCLTECH", "TECHM"):
        assert authed.post("/api/v1/stocks", json={"symbol": sym, "exchange": "NSE"}).status_code in (200, 201)
    return authed


def run_pipeline(monkeypatch, source):
    monkeypatch.setattr(pipeline, "get_source", lambda: source)
    return scheduler.update_all()


def stages():
    return {s["key"]: s for s in pipeline.last_result()["stages"]}


def test_all_nine_stages_run_and_are_saved(stocks, monkeypatch):
    run_pipeline(monkeypatch, FakeSource())
    st = stages()

    assert list(st) == [k for k, _ in pipeline.STAGES]
    assert st["data"]["status"] == "ok" and "5 of 5" in st["data"]["detail"]
    assert st["news"]["status"] == "skipped" and st["final"]["status"] == "ok"
    assert all("seconds" in s and s["attempts"] >= 1 for s in st.values())


def test_a_failing_stock_is_retried_and_can_recover(stocks, monkeypatch):
    class Flaky(FakeSource):
        calls = 0
        def fetch(self, sym, start):
            if sym.startswith("TCS"):
                Flaky.calls += 1
                if Flaky.calls == 1:
                    raise SourceError("blip")
            return super().fetch(sym, start)
    assert run_pipeline(monkeypatch, Flaky()) == {"updated": 5, "failed": []}
    d = stages()["data"]
    assert d["status"] == "ok" and d["attempts"] == 2


def test_a_stock_that_keeps_failing_is_reported_after_all_attempts(stocks, monkeypatch):
    class Down(FakeSource):
        def fetch(self, sym, start):
            if sym.startswith("TCS"):
                raise SourceError("down")
            return super().fetch(sym, start)
    assert run_pipeline(monkeypatch, Down()) == {"updated": 4, "failed": ["TCS"]}
    d = stages()["data"]
    assert d["status"] == "degraded" and d["attempts"] == 3 and "TCS" in d["detail"]
    assert pipeline.last_result()["gate"]["blocked"] is False        # 4 of 5 is enough: ideas still shown


def test_most_stocks_failing_blocks_the_ideas(stocks, monkeypatch):
    class Down(FakeSource):
        def fetch(self, sym, start):
            raise SourceError("down")
    run_pipeline(monkeypatch, Down())
    g = pipeline.last_result()["gate"]
    assert stages()["data"]["status"] == "failed" and g["blocked"] and "Data" in g["reasons"][0]
    with SessionLocal() as db:
        assert pipeline.gate(db)["blocked"]
    r = stocks.get("/api/v1/scanner/today").json()
    assert r["setups"] == [] and r["gate"]["blocked"]


def test_a_crashing_stage_is_retried_then_marked_failed_and_the_rest_still_run(stocks, monkeypatch):
    calls = []
    def boom(ctx):
        calls.append(1); raise RuntimeError("secret detail")
    monkeypatch.setitem(pipeline.RUNNERS, "rules", boom)
    run_pipeline(monkeypatch, FakeSource())
    st = stages()
    assert len(calls) == 3 and st["rules"]["status"] == "failed" and st["rules"]["attempts"] == 3
    assert "secret detail" not in st["rules"]["detail"]                # only the error type is kept
    assert st["limits"]["status"] == "ok" and pipeline.last_result()["gate"]["blocked"]


def test_weekdays_and_staleness():
    assert pipeline.weekdays_between(date(2026, 12, 17), date(2026, 12, 18)) == 1
    assert pipeline.weekdays_between(date(2026, 12, 18), date(2026, 12, 21)) == 1            # Fri -> Mon
    assert pipeline.weekdays_between(date(2026, 12, 18), date(2026, 12, 18)) == 0
    with SessionLocal() as db:
        assert pipeline.freshness(db, FRI_EVENING)["behind"] is None and not pipeline.freshness(db, FRI_EVENING)["stale"]   # empty database


def test_freshness_tolerates_one_holiday_but_not_two_missed_days(stocks, monkeypatch):
    run_pipeline(monkeypatch, FakeSource())                                                   # prices to Thu 17 Dec
    with SessionLocal() as db:
        assert not pipeline.freshness(db, FRI_EVENING)["stale"]                                # 1 day behind: fine
        assert not pipeline.freshness(db, datetime(2026, 12, 21, 9, 0, tzinfo=IST))["stale"]   # Monday morning, Friday not due yet... 1 behind
        late = pipeline.freshness(db, datetime(2026, 12, 22, 18, 0, tzinfo=IST))               # Tuesday evening: 3 weekdays behind
        assert late["stale"] and late["behind"] == 3
        assert pipeline.gate(db, datetime(2026, 12, 22, 18, 0, tzinfo=IST))["blocked"]


def test_stale_prices_hide_ideas_and_raise_a_critical_alert(stocks, monkeypatch):
    run_pipeline(monkeypatch, FakeSource())
    real = pipeline.freshness
    monkeypatch.setattr(pipeline, "freshness", lambda db, now=None: real(db, datetime(2026, 12, 29, 18, 0, tzinfo=IST)))
    r = stocks.get("/api/v1/scanner/today").json()
    assert r["setups"] == [] and r["gate"]["blocked"] and "trading days old" in r["gate"]["reasons"][0]
    with SessionLocal() as db:
        ev = alerts.build_events(db, date(2026, 12, 29))
    assert any(e["level"] == "critical" and "out of date" in e["title"] for e in ev)
    assert stocks.get("/api/v1/brief").json()["data"]["stale"] is True


def test_failed_stage_and_gate_alerts(stocks, monkeypatch):
    monkeypatch.setitem(pipeline.RUNNERS, "rules", lambda ctx: (_ for _ in ()).throw(RuntimeError("x")))
    run_pipeline(monkeypatch, FakeSource())
    with SessionLocal() as db:
        ev = alerts.build_events(db, date(2026, 12, 18))
    titles = [e["title"] for e in ev]
    gate = next(e for e in ev if e["title"] == "Buy ideas hidden: data check failed")
    assert "Rules" in gate["text"]
    assert titles.count("Buy ideas hidden: data check failed") == 1
    assert not any(t.startswith("Daily check failed") for t in titles)      # same problem, said once
    assert not any(t == "Last price update had problems" for t in titles)


def test_pipeline_endpoint_shows_the_nine_stages_and_the_gate(stocks, monkeypatch):
    run_pipeline(monkeypatch, FakeSource())
    d = stocks.get("/api/v1/pipeline").json()["daily"]
    assert [s["key"] for s in d["stages"]] == [k for k, _ in pipeline.STAGES] and "blocked" in d["gate"] and len(d["all"]) == 9
