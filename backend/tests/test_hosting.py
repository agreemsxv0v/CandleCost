import json
import sqlite3
from datetime import datetime, time, timezone
from pathlib import Path

import pytest
from app import crypto
from app.db.models import PipelineRun
from app.db.session import SessionLocal
from app.services import alerts, backup, scheduler
from app.services.scheduler import IST

AT = time(16, 30)


def make_db(path: Path, tables=backup.CRITICAL_TABLES):
    con = sqlite3.connect(path)
    for t in tables:
        con.execute(f'CREATE TABLE "{t}" (id INTEGER)'); con.execute(f'INSERT INTO "{t}" VALUES (1)')
    con.commit(); con.close()


@pytest.fixture
def enc(tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "STATUS_FILE", tmp_path / "status.json")
    monkeypatch.setattr(crypto, "encrypt_bytes", lambda b: b[::-1])          # stand-ins: the real key is not needed to test the flow
    monkeypatch.setattr(crypto, "decrypt_bytes", lambda b: b[::-1])
    return tmp_path


def test_verify_accepts_a_good_backup_and_counts_rows(enc):
    db = enc / "good.db"; make_db(db)
    f = enc / "candlecast-20261218-000000.db.enc"; f.write_bytes(db.read_bytes()[::-1])
    r = backup.verify(f)
    assert r["ok"] and r["rows"]["users"] == 1 and r["integrity"] == "ok"


def test_verify_rejects_unreadable_and_incomplete_backups(enc):
    bad = enc / "candlecast-1.db.enc"; bad.write_bytes(b"not a database at all" * 50)
    assert not backup.verify(bad)["ok"]
    part = enc / "p.db"; make_db(part, tables=("users",))
    f = enc / "candlecast-2.db.enc"; f.write_bytes(part.read_bytes()[::-1])
    r = backup.verify(f); assert not r["ok"] and "stocks" in r["missing"]


def test_make_backup_copies_off_machine_and_records_status(enc, monkeypatch):
    live = enc / "live.db"; make_db(live)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{live.as_posix()}"); monkeypatch.setenv("BACKUP_COPY_DIR", str(enc / "offsite")); monkeypatch.setenv("BACKUP_ENABLED", "true")
    from app.config import get_settings
    get_settings.cache_clear()
    try:
        out = backup.make_backup(enc / "local")
        assert out and (enc / "offsite" / out.name).exists()
        st = backup.last_status()
        assert st["ok"] and st["copied_to"].endswith("offsite")
    finally:
        get_settings.cache_clear()




def test_failed_backup_alerts(enc, monkeypatch):
    from datetime import date
    monkeypatch.setattr(backup, "last_status", lambda: {"ok": False, "file": "x.db.enc"})
    with SessionLocal() as db:
        ev = alerts.build_events(db, date(2026, 12, 18))
    assert any(e["level"] == "critical" and "Backup" in e["title"] for e in ev)


def test_last_due_and_missed_update():
    fri_evening = datetime(2026, 12, 18, 18, 0, tzinfo=IST)
    assert scheduler.last_due(fri_evening, AT) == datetime(2026, 12, 18, 16, 30, tzinfo=IST)
    assert scheduler.last_due(datetime(2026, 12, 19, 10, 0, tzinfo=IST), AT) == datetime(2026, 12, 18, 16, 30, tzinfo=IST)     # Saturday
    assert scheduler.last_due(datetime(2026, 12, 21, 9, 0, tzinfo=IST), AT) == datetime(2026, 12, 18, 16, 30, tzinfo=IST)      # Monday morning


def test_missed_update_only_when_nothing_ran_since(monkeypatch):
    now = datetime(2026, 12, 18, 18, 0, tzinfo=IST)
    with SessionLocal() as db:
        assert not scheduler.missed_update(now, AT)                                  # no runs ever: fresh install
        db.add(PipelineRun(trigger="nightly", started_at=datetime(2026, 12, 17, 11, 0, tzinfo=timezone.utc))); db.commit()
        assert scheduler.missed_update(now, AT)                                      # last run was Thursday, Friday's is missing
        db.add(PipelineRun(trigger="nightly", started_at=datetime(2026, 12, 18, 11, 5, tzinfo=timezone.utc))); db.commit()   # 16:35 IST
        assert not scheduler.missed_update(now, AT)


def test_site_is_served_with_spa_fallback_and_no_escape(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir(); (tmp_path / "index.html").write_text("<html>app</html>"); (tmp_path / "assets" / "a.js").write_text("x=1")
    (tmp_path.parent / "secret.txt").write_text("secret")
    monkeypatch.setenv("STATIC_DIR", str(tmp_path))
    from app.config import get_settings
    get_settings.cache_clear()
    import importlib, app.main as m
    try:
        m = importlib.reload(m)
        from fastapi.testclient import TestClient
        c = TestClient(m.app)
        assert "app" in c.get("/brief").text and c.get("/assets/a.js").text == "x=1"
        assert c.get("/assets/missing.js").status_code == 404 and c.get("/favicon.ico").status_code == 404
        assert c.get("/api/v1/nope").status_code == 404 and c.get("/health/live").json() == {"status": "ok"}
        assert "secret" not in c.get("/..%2fsecret.txt").text and "secret" not in c.get("/%2e%2e/secret.txt").text
    finally:
        monkeypatch.delenv("STATIC_DIR"); get_settings.cache_clear(); importlib.reload(m)
