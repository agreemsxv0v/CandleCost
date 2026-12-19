import time

import pyotp
import pytest

from app.api import auth as auth_module

U, P = "tester", "correct-horse"
NEW = "a-much-longer-passphrase-42"


def login(client, password=P, code=None, user=U):
    body = {"username": user, "password": password, **({"code": code} if code else {})}
    return client.post("/api/v1/auth/login", json=body)


def hdr(r):
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(autouse=True)
def reset_user():
    # users persist across the autouse create_all/drop_all only if the table is re-seeded; keep each test independent
    auth_module._failures.clear()
    yield


def test_change_password_signs_out_other_devices(client):
    a, b = login(client), login(client)
    assert client.get("/api/v1/auth/me", headers=hdr(a)).status_code == 200
    changed = client.post("/api/v1/auth/password", headers=hdr(a), json={"current_password": P, "new_password": NEW})
    assert changed.status_code == 200
    assert client.get("/api/v1/auth/me", headers=hdr(b)).status_code == 401          # other device signed out
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {changed.json()['access_token']}"}).status_code == 200
    assert login(client, P).status_code == 401 and login(client, NEW).status_code == 200


def test_password_policy_and_wrong_current(client):
    h = hdr(login(client))
    assert client.post("/api/v1/auth/password", headers=h, json={"current_password": "nope", "new_password": NEW}).status_code == 403
    for weak in ("short1", "tester-is-my-name-123", "aaaaaaaaaaaaaaaa"):
        assert client.post("/api/v1/auth/password", headers=h, json={"current_password": P, "new_password": weak}).status_code == 422


def test_lockout_is_stored_and_escalates(client):
    for _ in range(5):
        assert login(client, "wrong").status_code == 401
    r = login(client, P)  # even the right password is refused while locked
    assert r.status_code == 429 and "minute" in r.json()["detail"]


def test_two_factor_flow_and_replay_protection(client):
    h = hdr(login(client))
    setup = client.post("/api/v1/auth/2fa/setup", headers=h, json={"password": P}).json()
    totp = pyotp.TOTP(setup["secret"])
    assert client.post("/api/v1/auth/2fa/enable", headers=h, json={"code": "000000"}).status_code == 422
    en = client.post("/api/v1/auth/2fa/enable", headers=h, json={"code": totp.now()})
    assert en.status_code == 200 and len(en.json()["recovery_codes"]) == 10
    assert login(client).json() == {"two_factor_required": True}                     # password alone is not enough
    assert login(client, code="123456").status_code == 401
    # the code used to enable 2FA cannot be replayed; wait for the next one by using an adjacent step
    nxt = totp.at(time.time() + 30)
    ok = login(client, code=nxt)
    assert ok.status_code == 200 and "access_token" in ok.json()
    assert login(client, code=nxt).status_code == 401                                  # same code twice is refused
    # a recovery code works once in place of the app
    rc = en.json()["recovery_codes"][0]
    assert login(client, code=rc).status_code == 200 and login(client, code=rc).status_code == 401


def test_forgot_password_with_recovery_code(client):
    h = hdr(login(client))
    codes = client.post("/api/v1/auth/recovery-codes", headers=h, json={"password": P}).json()["recovery_codes"]
    assert len(codes) == 10
    bad = client.post("/api/v1/auth/recover", json={"username": U, "recovery_code": "AAAA-BBBB-CCCC", "new_password": NEW})
    assert bad.status_code == 401
    weak = client.post("/api/v1/auth/recover", json={"username": U, "recovery_code": codes[0], "new_password": "short"})
    assert weak.status_code == 422                                                      # weak password does not burn the code
    ok = client.post("/api/v1/auth/recover", json={"username": U, "recovery_code": codes[0], "new_password": NEW})
    assert ok.status_code == 200
    again = client.post("/api/v1/auth/recover", json={"username": U, "recovery_code": codes[0], "new_password": "another-long-passphrase-9"})
    assert again.status_code == 401                                                     # codes are single use
    assert login(client, NEW).status_code == 200
    assert client.get("/api/v1/auth/me", headers=h).status_code == 401                 # old sessions are dead


def test_history_and_logout_all(client):
    a = login(client)
    login(client, "wrong")
    events = client.get("/api/v1/auth/history", headers=hdr(a)).json()
    assert [e["ok"] for e in events][:2] == [False, True] and events[0]["detail"] == "wrong password"
    assert client.post("/api/v1/auth/logout-all", headers=hdr(a)).status_code == 200
    assert client.get("/api/v1/auth/me", headers=hdr(a)).status_code == 401


def test_journal_notes_are_encrypted_at_rest(authed):
    from sqlalchemy import text
    from app.db.session import engine

    authed.post("/api/v1/stocks", json={"symbol": "TCS", "exchange": "NSE"})
    t = {"symbol": "TCS", "entry_date": "2026-12-01", "entry_price": 100, "stop": 95, "shares": 1, "note": "my private thought"}
    assert authed.post("/api/v1/journal", json=t).json()["note"] == "my private thought"
    with engine.connect() as c:
        raw = c.execute(text("select note from journal_trades")).scalar()
    assert raw.startswith("enc1:") and "private" not in raw
    assert authed.get("/api/v1/journal").json()["trades"][0]["note"] == "my private thought"


def test_encrypted_backup_roundtrip(tmp_path, authed):
    from app.services import backup
    authed.post("/api/v1/stocks", json={"symbol": "TCS", "exchange": "NSE"})
    authed.post("/api/v1/journal", json={"symbol": "TCS", "entry_date": "2026-12-01", "entry_price": 100, "stop": 95, "shares": 1})
    from app.config import get_settings
    get_settings().backup_enabled = True  # this test is about backups, so switch them on for its duration
    try:
        out = backup.make_backup(tmp_path)
    finally:
        get_settings().backup_enabled = False
    assert out is not None and out.suffix == ".enc"
    assert not out.read_bytes().startswith(b"SQLite format 3")                         # unreadable without the key
    plain = tmp_path / "restored.db"
    backup.restore_to(out, plain)
    assert plain.read_bytes().startswith(b"SQLite format 3")


def test_security_headers(client):
    r = client.get("/health/live")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
