from datetime import datetime, time

from app.services.scheduler import IST, next_run, update_all
from app.services.sources import get_source
from app.api import stocks  # noqa: F401


def test_next_run_same_day_and_weekend_skip():
    at = time(16, 30)
    assert next_run(datetime(2026, 12, 17, 10, 0, tzinfo=IST), at) == datetime(2026, 12, 17, 16, 30, tzinfo=IST)  # Thu
    assert next_run(datetime(2026, 12, 17, 17, 0, tzinfo=IST), at) == datetime(2026, 12, 18, 16, 30, tzinfo=IST)  # Fri
    assert next_run(datetime(2026, 12, 18, 17, 0, tzinfo=IST), at) == datetime(2026, 12, 21, 16, 30, tzinfo=IST)  # -> Mon


def test_update_all_continues_after_failure(authed, monkeypatch):
    from tests.conftest import FakeSource
    from app.services import scheduler

    authed.app.dependency_overrides.clear()
    for sym in ("TCS", "INFY"):
        assert authed.post("/api/v1/stocks", json={"symbol": sym, "exchange": "NSE"}).status_code in (200, 201)

    class Flaky(FakeSource):
        def fetch(self, yf_symbol, start):
            if yf_symbol.startswith("TCS"):
                from app.services.sources import SourceError
                raise SourceError("down")
            return super().fetch(yf_symbol, start)

    monkeypatch.setattr(scheduler, "get_source", lambda: Flaky())
    assert update_all() == {"updated": 1, "failed": ["TCS"]}
    run = authed.get("/api/v1/pipeline").json()["runs"][0]
    assert run["status"] == "partial" and run["failed"] == ["TCS"] and run["updated"] == 1
