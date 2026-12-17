import numpy as np
import pandas as pd

from app.services import screener


def frame(close):
    close = np.asarray(close, float)
    return pd.DataFrame({"date": pd.date_range("2025-01-01", periods=len(close)).date, "open": close, "high": close * 1.01, "low": close * 0.99,
                         "close": close, "volume": 1_000_000})


def test_strong_uptrend_passes_all_rules():
    df = frame(np.linspace(50, 200, 300))
    rules = screener.trend_template(df, rs=95)
    assert all(r.ok for r in rules) and screener.verdict(rules) == "Pass"


def test_downtrend_fails():
    df = frame(np.linspace(200, 50, 300))
    rules = screener.trend_template(df, rs=10)
    assert screener.verdict(rules) == "Fail" and not rules[0].ok


def test_one_miss_is_watch():
    rules = screener.trend_template(frame(np.linspace(50, 200, 300)), rs=40)
    assert [r.ok for r in rules].count(False) == 1 and screener.verdict(rules) == "Watch"


def test_short_history_not_judged():
    assert screener.trend_template(frame(np.linspace(50, 80, 100)), rs=90) is None
    assert screener.rs_score(frame(np.linspace(50, 80, 100))["close"]) is None


def test_rs_ranks_are_percentiles():
    r = screener.rs_ratings({"a": 0.5, "b": 0.1, "c": -0.2, "d": None})
    assert r["a"] > r["b"] > r["c"] and r["d"] is None and 1 <= r["c"] and r["a"] <= 99


def test_scanner_endpoint(authed):
    authed.post("/api/v1/stocks", json={"symbol": "TCS", "exchange": "NSE"})
    rows = authed.get("/api/v1/scanner?market=IN").json()
    assert rows[0]["symbol"] == "TCS" and rows[0]["verdict"] in ("Pass", "Watch", "Fail") and len(rows[0]["rules"]) == 8
    assert authed.get("/api/v1/scanner?market=US").json() == []


def test_today_endpoint(authed):
    authed.post("/api/v1/stocks", json={"symbol": "TCS", "exchange": "NSE"})
    d = authed.get("/api/v1/scanner/today?market=IN").json()
    assert d["scanned"] == 1 and len(d["funnel"]) == 9 and d["funnel"][0]["value"] == 1
    assert [f["value"] for f in d["funnel"]] == sorted((f["value"] for f in d["funnel"]), reverse=True)
    assert d["breadth"]["mood"] in ("Risk-on", "Mixed", "Risk-off")
    empty = authed.get("/api/v1/scanner/today?market=US").json()
    assert empty["scanned"] == 0 and empty["breadth"]["mood"] is None and empty["funnel"][0]["value"] == 0
