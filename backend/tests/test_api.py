import numpy as np
import pandas as pd

from app.services.indicators import compute
from app.services.validation import clean_candles


def test_health(client):
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").json()["database"] == "ok"


def test_login_ok_and_me(client):
    r = client.post("/api/v1/auth/login", json={"username": "tester", "password": "correct-horse"})
    assert r.status_code == 200
    tok = r.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()["username"] == "tester"


def test_login_wrong_password_and_unknown_user(client):
    assert client.post("/api/v1/auth/login", json={"username": "tester", "password": "nope"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": "ghost", "password": "correct-horse"}).status_code == 401


def test_login_lockout_after_repeated_failures(client):
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"username": "tester", "password": "bad"})
    r = client.post("/api/v1/auth/login", json={"username": "tester", "password": "correct-horse"})
    assert r.status_code == 429


def test_protected_routes_need_token(client):
    assert client.get("/api/v1/stocks").status_code == 401
    assert client.get("/api/v1/stocks", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_add_list_candles_delete(authed):
    r = authed.post("/api/v1/stocks", json={"symbol": "reliance", "exchange": "NSE"})
    assert r.status_code == 201, r.text
    assert r.json()["symbol"] == "RELIANCE" and r.json()["price"] is not None and r.json()["currency"] == "INR"
    assert len(authed.get("/api/v1/stocks").json()) == 1
    assert authed.post("/api/v1/stocks", json={"symbol": "RELIANCE", "exchange": "NSE"}).status_code == 409

    c = authed.get("/api/v1/stocks/RELIANCE/candles?range=1m").json()
    assert len(c["candles"]) == 21
    last = c["candles"][-1]
    assert last["sma200"] is not None and last["rsi14"] is not None  # computed from full history even on a 1m view
    assert len(authed.get("/api/v1/stocks/RELIANCE.NS/candles?range=1w").json()["candles"]) == 5  # .NS accepted

    assert authed.delete("/api/v1/stocks/RELIANCE").status_code == 204
    assert authed.get("/api/v1/stocks/RELIANCE/candles").status_code == 404


def test_bad_ticker_is_rejected_and_not_stored(authed):
    assert authed.post("/api/v1/stocks", json={"symbol": "BADCO", "exchange": "NSE"}).status_code == 422
    assert authed.get("/api/v1/stocks").json() == []
    assert authed.post("/api/v1/stocks", json={"symbol": "bad symbol!", "exchange": "NSE"}).status_code == 422


def test_refresh_is_idempotent(authed):
    authed.post("/api/v1/stocks", json={"symbol": "TCS", "exchange": "NSE"})
    r = authed.post("/api/v1/stocks/TCS/refresh").json()
    assert r["inserted"] == 0 and r["updated"] == 0
    assert len(authed.get("/api/v1/stocks/TCS/candles?range=all").json()["candles"]) == 300


def test_indicators_do_not_look_ahead():
    close = pd.Series(np.arange(1, 301, dtype=float))
    df = pd.DataFrame({"date": range(300), "open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000})
    full = compute(df)
    cut = compute(df.iloc[:250])
    # a value computed with less future data must be identical: nothing depends on later rows
    assert np.allclose(full["sma50"].iloc[:250].dropna(), cut["sma50"].dropna())
    assert np.allclose(full["rsi14"].iloc[:250].dropna(), cut["rsi14"].dropna())
    assert full["sma200"].iloc[:199].isna().all() and not np.isnan(full["sma200"].iloc[199])


def test_validation_drops_bad_rows_and_flags_jumps():
    df = pd.DataFrame({
        "date": [1, 2, 3, 4, 4],
        "open": [10, 10, 10, 10, 10], "high": [11, 9, 11, 30, 30], "low": [9, 10, 9, 9, 9],
        "close": [10, 10, 10, 20, 20], "volume": [1, 1, 1, 1, 1],
    })
    out, issues = clean_candles(df)
    assert list(out["date"]) == [1, 3, 4]            # row 2 had high<low; duplicate date 4 collapsed
    assert any("impossible" in i for i in issues) and any("40%" in i for i in issues)


def test_indices_endpoint_needs_login_and_returns_a_list(client, authed):
    assert client.get("/api/v1/market/indices", headers={"Authorization": "Bearer garbage"}).status_code == 401
    r = authed.get("/api/v1/market/indices")
    assert r.status_code == 200 and r.json() == []


def test_backtest_endpoint_requires_login_and_returns_state(authed):
    r = authed.get("/api/v1/backtest/setups")
    assert r.status_code == 200 and r.json()["running"] is False
    authed.headers["Authorization"] = "Bearer garbage"
    assert authed.get("/api/v1/backtest/setups").status_code == 401
