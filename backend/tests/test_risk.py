import numpy as np
import pandas as pd

from app.services.risk import risk_card


def frame(n=60, price=100.0, rng=2.0):
    c = np.full(n, price)
    return pd.DataFrame({"date": pd.date_range("2026-01-01", periods=n).date, "open": c, "high": c + rng / 2, "low": c - rng / 2, "close": c, "volume": 1000})


def test_sizing_follows_risk_rules():
    r = risk_card(frame(), 200000, 1.0, 20.0, 2.0, 2.0, 0.27)
    # ATR ~2 -> stop 4 below -> 1% of 200000 = 2000 risk -> 500 shares by risk, but 20% cap = 400 shares
    assert r["entry"] == 100 and r["stop"] == 96 and r["target"] == 108 and r["shares"] == 400 and r["position_pct"] == 20.0
    assert r["max_loss_pct"] <= 1.0 + 0.3


def test_risk_limit_binds_when_stop_is_wide():
    r = risk_card(frame(rng=20.0), 200000, 1.0, 20.0, 2.0, 2.0, 0.27)  # per-share risk 40 -> 50 shares
    assert r["shares"] == 50 and r["stop"] == 60


def test_too_expensive_gives_zero_shares():
    r = risk_card(frame(price=500000.0, rng=4000.0), 200000, 1.0, 20.0, 2.0, 2.0, 0.27)
    assert r["shares"] == 0 and not r["affordable"]


def test_not_enough_history():
    assert risk_card(frame(n=10), 200000, 1.0, 20.0, 2.0, 2.0, 0.27) is None


def test_planner_endpoint(authed):
    authed.post("/api/v1/stocks", json={"symbol": "TCS", "exchange": "NSE"})
    last = authed.get("/api/v1/stocks/TCS").json()["price"]
    ok = authed.post("/api/v1/planner/check", json={"symbol": "tcs", "entry": last, "stop": last * 0.95}).json()
    assert ok["card"]["shares"] > 0 and len(ok["checks"]) >= 5 and ok["overall"] in ("ok", "warn", "fail")
    assert authed.post("/api/v1/planner/check", json={"symbol": "TCS", "entry": last, "stop": last * 1.1}).status_code == 422
    assert authed.post("/api/v1/planner/check", json={"symbol": "NOPE", "entry": 10, "stop": 9}).status_code == 404
    chasing = authed.post("/api/v1/planner/check", json={"symbol": "TCS", "entry": last * 1.2, "stop": last * 1.1}).json()
    assert any(c["level"] != "ok" and "chasing" in c["label"] for c in chasing["checks"])


def test_planner_flags_a_stop_inside_daily_noise(authed):
    authed.post("/api/v1/stocks", json={"symbol": "TCS", "exchange": "NSE"})
    last = authed.get("/api/v1/stocks/TCS").json()["price"]
    d = authed.post("/api/v1/planner/check", json={"symbol": "TCS", "entry": last, "stop": last - 0.01, "target": last + 1}).json()
    noise = [c for c in d["checks"] if "daily" in c["label"] and "range" in c["label"] or "noise" in c["label"]]
    assert noise and all(c["level"] == "fail" for c in noise) and d["overall"] == "fail"
