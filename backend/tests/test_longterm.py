from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest
from app.db.models import JournalTrade, PriceDaily, Stock
from app.db.session import SessionLocal
from app.services import alerts, lt_backtest, longterm


def daily(prices, start=date(2020, 1, 6)):
    """Weekday candles from a list of closes (open = previous close, small range)."""
    days, d = [], start
    while len(days) < len(prices):
        if d.weekday() < 5:
            days.append(d)
        d += timedelta(days=1)
    c = np.asarray(prices, float)
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"date": days, "open": o, "high": np.maximum(o, c) * 1.002, "low": np.minimum(o, c) * 0.998, "close": c, "volume": 1000})


def trend(weeks, weekly_growth, start=100.0, noise=0.0, seed=1):
    rng = np.random.default_rng(seed)
    n = weeks * 5
    return start * (1 + weekly_growth / 5) ** np.arange(n) * (1 + rng.normal(0, noise, n))


def test_weekly_candles_end_on_friday_and_aggregate_correctly():
    df = daily([10, 11, 12, 13, 14, 15, 16, 17, 18, 19])             # two full weeks
    w = longterm.weekly(df)
    assert len(w) == 2 and all(d.weekday() == 4 for d in w.index)
    assert w["close"].iloc[0] == 14 and w["open"].iloc[0] == 10 and w["volume"].iloc[0] == 5000
    assert w["high"].iloc[0] >= 14 and w["low"].iloc[0] <= 10


def test_stages():
    nifty = longterm.weekly(daily(trend(130, 0.0)))
    up = longterm.add_trend(longterm.weekly(daily(trend(130, 0.012))), nifty).iloc[-1]
    down = longterm.add_trend(longterm.weekly(daily(trend(130, -0.012, start=300))), nifty).iloc[-1]
    assert up["stage"] == 2 and up["candidate"] and up["rs26"] > 0
    assert down["stage"] == 4 and not down["candidate"]
    short = longterm.add_trend(longterm.weekly(daily(trend(20, 0.01))), nifty)
    assert (short["stage"] == 0).all()                                # too little history to judge


def test_a_strong_stock_is_not_a_candidate_when_the_index_is_stronger():
    stock = longterm.weekly(daily(trend(130, 0.005)))
    weak_index = longterm.weekly(daily(trend(130, 0.0)))
    strong_index = longterm.weekly(daily(trend(130, 0.012)))
    assert longterm.add_trend(stock, weak_index).iloc[-1]["candidate"]
    assert not longterm.add_trend(stock, strong_index).iloc[-1]["candidate"]


def test_nothing_looks_ahead():
    """The numbers for a past week must be identical whether or not later weeks exist."""
    stock = longterm.weekly(daily(trend(160, 0.006, noise=0.01)))
    nifty = longterm.weekly(daily(trend(160, 0.003, noise=0.005, seed=2)))
    full = longterm.add_trend(stock, nifty)
    cut = 120
    part = longterm.add_trend(stock.iloc[:cut], nifty.iloc[:cut])
    cols = ["ma10", "ma30", "slope", "ret26", "ret52", "rs26", "from_high", "stage", "candidate"]
    pd.testing.assert_frame_equal(full.iloc[:cut][cols], part[cols], check_dtype=False)


def test_business_flags_are_plain_and_bank_aware():
    f = {"pe": 90, "roe": 0.05, "debt_equity": 300, "earn_growth": -0.3, "rev_growth": -0.05}
    flags = longterm.business_flags(f, "Industrials")
    assert any("Expensive" in x for x in flags) and any("return on equity" in x for x in flags) and any("High debt" in x for x in flags)
    assert any("Earnings falling" in x for x in flags) and any("Sales shrinking" in x for x in flags)
    bank = longterm.business_flags({"pe": 15, "roe": 0.05, "debt_equity": 900}, "Financial Services")
    assert bank == []                                                 # lenders are not judged on debt or ROE this way
    assert longterm.business_flags({"pe": 12, "roe": 0.2, "debt_equity": 30, "earn_growth": 0.2, "rev_growth": 0.1}, "Technology") == []


def test_direction():
    assert longterm.direction({"earn_growth": 0.3, "rev_growth": 0.15}) == "Improving"
    assert longterm.direction({"earn_growth": -0.3, "rev_growth": 0.1}) == "Weakening"
    assert longterm.direction({"earn_growth": 0.02, "rev_growth": 0.04}) == "Steady"
    assert longterm.direction({}) is None


def add_stock(db, sym, prices, exchange="NSE", watch=True, name=None, sector="Technology", start=date(2020, 1, 6)):
    s = Stock(symbol=sym, exchange=exchange, yf_symbol=sym + ".NS", name=name or sym + " Ltd", currency="INR", sector=sector, in_watchlist=watch)
    db.add(s); db.flush()
    for r in daily(prices, start).itertuples():
        db.add(PriceDaily(stock_id=s.id, date=r.date, open=r.open, high=r.high, low=r.low, close=r.close, volume=r.volume, source="t"))
    db.commit()
    return s


def test_fundamentals_refresh_keeps_old_numbers_and_stops_when_the_source_is_down(authed, monkeypatch, tmp_path):
    monkeypatch.setattr(longterm, "FUND_FILE", tmp_path / "f.json")
    monkeypatch.setattr(longterm, "_time", type("T", (), {"sleep": staticmethod(lambda s: None), "monotonic": staticmethod(lambda: 0.0)}))
    with SessionLocal() as db:
        for i in range(6):
            add_stock(db, f"S{i}", trend(5, 0.0))
        assert longterm.fundamentals_due()
        r = longterm.refresh_fundamentals(db, fetch=lambda sym: {"pe": 10.0, "roe": 0.2})
        assert r["ok"] == 6 and not longterm.fundamentals_due()
        calls = []
        def dead(sym):
            calls.append(sym); raise RuntimeError("down")
        r2 = longterm.refresh_fundamentals(db, fetch=dead)
        assert len(calls) == 3 and len(r2["failed"]) == 6              # three failures in a row: stop asking
        assert len(longterm.load_fundamentals()["items"]) == 6        # the earlier numbers are kept


def test_backtest_needs_the_index(authed):
    with SessionLocal() as db:
        add_stock(db, "AAA", trend(130, 0.01))
        with pytest.raises(ValueError, match="Nifty 50"):
            lt_backtest.run_backtest(db)


def test_backtest_runs_end_to_end_with_costs_and_next_open_entries(authed):
    with SessionLocal() as db:
        add_stock(db, "NIFTY50", trend(260, 0.002), exchange="INDEX", watch=False)
        for i, g in enumerate((0.010, 0.008, 0.012)):             # flat for a year and a half, then a steady climb: fresh signals appear
            flat = trend(80, 0.0, noise=0.004, seed=i + 3)
            climb = flat[-1] * (1 + g / 5) ** np.arange(1, 181 * 5 // 1 + 1) * (1 + np.random.default_rng(i).normal(0, 0.004, 905))
            add_stock(db, f"S{i}", np.r_[flat, climb][:1300])
        res = lt_backtest.run_backtest(db)
    a = res["hold_26_weeks"]
    assert a["n"] > 0 and res["stocks"] == 3 and res["period"]["first"]
    assert 5 < a["avg_ret"] < 60                                      # about 26 weeks of ~1% a week, less costs
    assert a["avg_excess"] == pytest.approx(a["avg_ret"] - a["avg_nifty"], abs=0.3)
    assert res["verdict"]["level"] in ("none", "weak", "edge", "unclear") and "caveat" in res


def test_verdict_levels():
    base = {"first_half": {"avg_excess": 3}, "second_half": {"avg_excess": 3}, "benchmarks": {"Any stock, any week": {"avg_excess": 0.3}}}
    mk = lambda **k: {**base, "hold_26_weeks": {"n": 100, "avg_excess": 4, "beat_nifty_pct": 60, **k}}      # noqa: E731
    assert lt_backtest.verdict(mk())["level"] == "edge"
    assert lt_backtest.verdict(mk(avg_excess=1.2))["level"] == "weak"
    assert lt_backtest.verdict(mk(avg_excess=0.5))["level"] == "none"
    assert lt_backtest.verdict(mk(n=20))["level"] == "unclear"
    flat = {**base, "benchmarks": {"Any stock, any week": {"avg_excess": 5.0}}}
    assert lt_backtest.verdict({**flat, "hold_26_weeks": {"n": 100, "avg_excess": 3, "beat_nifty_pct": 60}})["level"] == "none"   # any stock did better


def test_api_shapes_auth_and_unknown_stock(authed):
    with SessionLocal() as db:
        add_stock(db, "NIFTY50", trend(130, 0.002), exchange="INDEX", watch=False)
        add_stock(db, "UPUP", trend(130, 0.012), sector="Industrials")
        add_stock(db, "SHORT", trend(10, 0.01))
    r = authed.get("/api/v1/longterm").json()
    assert [x["symbol"] for x in r["rows"]] == ["UPUP"] and r["rows"][0]["candidate"] and r["rules"]["max_position_pct"] == 10
    d = authed.get("/api/v1/longterm/UPUP").json()
    assert d["row"]["stage_name"] == "Advancing" and len(d["series"]) == 104 and d["guide"]["max_amount"] == 20000 and d["guide"]["tranche_amount"] == 6667
    assert authed.get("/api/v1/longterm/SHORT").json()["enough_history"] is False        # not enough weeks: say so, do not guess
    assert authed.get("/api/v1/longterm/NOPE").status_code == 404
    assert authed.get("/api/v1/longterm/backtest").json()["result"] is None
    authed.headers["Authorization"] = "Bearer garbage"
    assert authed.get("/api/v1/longterm").status_code == 401 and authed.post("/api/v1/longterm/backtest/run").status_code == 401


def test_weekly_alerts_only_late_in_the_week(authed, monkeypatch):
    lt = {"rows": [{"symbol": "ABC", "price": 90.0, "ma30": 100.0, "candidate": False, "weeks_in_stage": 3},
                   {"symbol": "NEW", "price": 150.0, "ma30": 120.0, "candidate": True, "weeks_in_stage": 1}]}
    monkeypatch.setattr(longterm, "summary", lambda db: lt)
    with SessionLocal() as db:
        db.add(JournalTrade(symbol="ABC", entry_date=date(2026, 11, 2), entry_price=100, stop=80, shares=10)); db.commit()
        fri = alerts.build_events(db, date(2026, 12, 18))
        wed = alerts.build_events(db, date(2026, 12, 16))
    titles = [e["title"] for e in fri]
    assert "Long-term check: ABC is below its 30-week average" in titles and "New long-term candidates this week" in titles
    assert not any("Long-term" in e["title"] or "long-term" in e["title"] for e in wed)
