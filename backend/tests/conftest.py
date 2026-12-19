import os
import tempfile
from datetime import date, timedelta
from pathlib import Path

# Test settings must be in place before the app is imported.
_tmp = Path(tempfile.mkdtemp()) / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp.as_posix()}"
os.environ["SECRET_KEY"] = "test-secret-key-test-secret-key-test-secret-key"
os.environ["ADMIN_USERNAME"] = "tester"
os.environ["PIPELINE_RETRY_DELAY_S"] = "0"  # do not wait between retries in tests
# Real credentials in backend/.env must never reach the tests: an empty value here overrides the .env file.
for _k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "UPSTOX_ANALYTICS_TOKEN"):
    os.environ[_k] = ""
os.environ["FUNDAMENTALS_ENABLED"] = "false"
os.environ["DISCOVER_ENABLED"] = "false"
os.environ["NEWS_ENABLED"] = "false"  # tests must never contact the news source; news tests use a fake one
os.environ["BACKUP_ENABLED"] = "false"  # tests must not write backups into the real data folder
from app.security import hash_password  # noqa: E402

os.environ["ADMIN_PASSWORD_HASH"] = hash_password("correct-horse")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.api import auth as auth_module  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.sources import Meta, SourceError, get_source  # noqa: E402


class FakeSource:
    name = "fake"

    def __init__(self, n=300):
        self.n = n

    def fetch(self, yf_symbol, start):
        if yf_symbol.startswith("BAD"):
            raise SourceError("no data")
        rng = np.random.default_rng(1)
        days, d = [], date(2026, 12, 17)
        while len(days) < self.n:
            if d.weekday() < 5:
                days.append(d)
            d -= timedelta(days=1)
        days.reverse()
        close = 100 + np.cumsum(rng.normal(0.2, 1.0, self.n))
        df = pd.DataFrame({"date": days, "open": close - 0.3, "high": close + 1, "low": close - 1, "close": close, "volume": rng.integers(1_000_000, 2_000_000, self.n)})
        return df if start is None else df[df["date"] >= start]

    def meta(self, yf_symbol):
        return Meta(name=f"{yf_symbol} Ltd", sector="Tech", currency="INR")


@pytest.fixture(autouse=True)
def isolated_state(tmp_path, monkeypatch):
    """Saved pipeline results and alert history must not touch (or read) the real data folder."""
    from app.services import alerts, pipeline
    monkeypatch.setattr(pipeline, "STATE_FILE", tmp_path / "pipeline_state.json")
    monkeypatch.setattr(alerts, "SENT_FILE", tmp_path / "alerts_sent.json")
    from app.api import scanner
    scanner._cache.clear()                                                     # a cached scan from another test's database must never leak in
    from app.services import news
    monkeypatch.setattr(news, "CACHE_FILE", tmp_path / "news.json")
    from app.services import discover
    monkeypatch.setattr(discover, "CACHE_FILE", tmp_path / "discover.json")
    monkeypatch.setattr(discover, "US_CACHE_FILE", tmp_path / "discover_us.json")
    monkeypatch.setattr(discover, "US_UNIVERSE_FILE", tmp_path / "us_universe.csv")
    monkeypatch.setattr(discover, "INSTRUMENTS_FILE", tmp_path / "no_instruments.json.gz")   # tests never read the real company list


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    auth_module._failures.clear()
    yield


@pytest.fixture
def client():
    app.dependency_overrides[get_source] = lambda: FakeSource()
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def authed(client):
    tok = client.post("/api/v1/auth/login", json={"username": "tester", "password": "correct-horse"}).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {tok}"
    return client
