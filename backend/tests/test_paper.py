from datetime import date, timedelta

import pytest
from app.db.models import PaperTrade, PriceDaily, Stock
from app.db.session import SessionLocal
from app.services import paper


def add_stock(db, bars, symbol="ABC"):
    """bars: list of (open, high, low, close). 40 calm bars at 100 come first so ATR is about 1.0."""
    rows = [(100, 100.5, 99.5, 100)] * 40 + bars
    st = Stock(symbol=symbol, exchange="NSE", yf_symbol=symbol + ".NS", name=symbol, currency="INR")
    db.add(st); db.flush()
    d = date(2026, 1, 5)
    for k, (o, h, l, c) in enumerate(rows):
        db.add(PriceDaily(stock_id=st.id, date=d + timedelta(days=k), open=o, high=h, low=l, close=c, volume=1000, source="t"))
    db.commit()
    return st, d + timedelta(days=39)            # the signal date is the last calm bar


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


def test_take_creates_a_pending_trade_and_blocks_a_duplicate(db):
    add_stock(db, [])
    t = paper.take(db, "abc", {"type": "Breakout", "label": "Breakout on volume"})
    assert t.status == "pending" and t.setup_type == "Breakout" and t.atr > 0
    with pytest.raises(ValueError, match="already"):
        paper.take(db, "ABC", None)


def test_take_refuses_unknown_symbols(db):
    with pytest.raises(ValueError, match="no usable"):
        paper.take(db, "NOPE", None)


def test_pending_stays_pending_until_the_next_day_exists(db):
    add_stock(db, [])
    t = paper.take(db, "ABC", None)
    assert paper.update(db) == {"opened": 0, "closed": 0} and db.get(PaperTrade, t.id).status == "pending"


def test_enters_at_the_next_open_and_hits_the_target(db):
    st, sig = add_stock(db, [(101, 101.5, 100.5, 101), (101, 110, 100.8, 109)])     # bar 1 opens at 101, bar 2 reaches the target
    t = paper.take(db, "ABC", None)
    t.signal_date = sig; db.commit()
    paper.update(db); db.refresh(t)
    assert t.entry_price == 101 and t.entry_date == sig + timedelta(days=1)
    assert t.stop < 101 < t.target and t.shares > 0
    assert t.status == "closed" and t.exit_reason == "target" and t.r_multiple > 1.5 and t.pnl > 0


def test_stop_loss_closes_with_a_loss(db):
    st, sig = add_stock(db, [(101, 101.5, 100.5, 101), (100.5, 100.8, 90, 91)])
    t = paper.take(db, "ABC", None); t.signal_date = sig; db.commit()
    paper.update(db); db.refresh(t)
    assert t.exit_reason == "stop" and t.r_multiple < -0.9 and t.pnl < 0


def test_open_trade_stays_open_and_is_marked_to_the_last_close(db):
    st, sig = add_stock(db, [(101, 101.5, 100.5, 101), (101, 101.8, 100.9, 101.5)])
    t = paper.take(db, "ABC", None); t.signal_date = sig; db.commit()
    paper.update(db); db.refresh(t)
    assert t.status == "open" and t.exit_price is None
    v = paper.open_view(db, t)
    assert v["last"] == 101.5 and v["unrealized_r"] > 0 and v["to_stop_pct"] > 0


def test_update_is_safe_to_run_twice(db):
    st, sig = add_stock(db, [(101, 101.5, 100.5, 101), (101, 110, 100.8, 109)])
    t = paper.take(db, "ABC", None); t.signal_date = sig; db.commit()
    paper.update(db); db.refresh(t); first = (t.exit_price, t.r_multiple, t.pnl)
    assert paper.update(db) == {"opened": 0, "closed": 0}
    db.refresh(t); assert (t.exit_price, t.r_multiple, t.pnl) == first


def test_summary_and_equity_skip_nothing_unfinished(db):
    st, sig = add_stock(db, [(101, 101.5, 100.5, 101), (101, 110, 100.8, 109)])
    t = paper.take(db, "ABC", None); t.signal_date = sig; db.commit(); paper.update(db); db.refresh(t)
    s = paper.summary([t]); e = paper.equity([t])
    assert s["n"] == 1 and s["win_rate"] == 1.0 and s["pnl"] == round(t.pnl) and e[-1]["r"] == round(t.r_multiple, 2)
    assert paper.summary([]) == {"n": 0, "pnl": 0}


def test_api_needs_login_and_starts_empty(authed):
    r = authed.get("/api/v1/paper")
    assert r.status_code == 200 and r.json()["open"] == [] and r.json()["summary"]["n"] == 0
    assert authed.post("/api/v1/paper", json={"symbol": "ZZZ"}).status_code == 404
    assert authed.delete("/api/v1/paper/999").status_code == 404
    authed.headers["Authorization"] = "Bearer garbage"
    assert authed.get("/api/v1/paper").status_code == 401


def test_closes_after_20_days_if_neither_level_is_touched(db):
    drift = [(101, 101.6, 100.6, 101)] + [(101, 101.4, 100.7, 101)] * 25            # quiet: never reaches the stop or the target
    st, sig = add_stock(db, drift)
    t = paper.take(db, "ABC", None); t.signal_date = sig; db.commit()
    paper.update(db); db.refresh(t)
    assert t.status == "closed" and t.exit_reason == "time" and t.days == 20 and t.exit_price == 101


def test_only_waiting_trades_can_be_cancelled_and_stocks_with_trades_stay(authed, db):
    st, sig = add_stock(db, [(100, 100.5, 99.5, 100)] * 5)
    t = paper.take(db, "ABC", None)
    assert authed.delete(f"/api/v1/stocks/ABC").status_code == 409          # a running paper trade blocks removing the stock
    t.status, t.entry_date, t.entry_price = "closed", sig, 100.0
    db.commit()
    assert authed.delete(f"/api/v1/paper/{t.id}").status_code == 409        # a finished trade cannot be erased
    t.status = "pending"
    db.commit()
    assert authed.delete(f"/api/v1/paper/{t.id}").status_code == 204        # a waiting one can be cancelled


def test_stale_prices_refuse_a_new_trade(db):
    add_stock(db, [(100, 100.5, 99.5, 100)] * 5)            # these candles are from months ago
    why = paper.stale_reason(db, "ABC")
    assert why and "behind" in why
    from datetime import datetime
    from app.services.scheduler import IST
    last = db.scalar(__import__("sqlalchemy").select(PriceDaily.date).order_by(PriceDaily.date.desc()).limit(1))
    assert paper.stale_reason(db, "ABC", datetime.combine(last, datetime.min.time(), IST).replace(hour=20)) is None   # prices are current


def test_a_symbol_on_both_exchanges_uses_nse(db):
    add_stock(db, [(100, 100.5, 99.5, 100)] * 5)
    bse = Stock(symbol="ABC", exchange="BSE", yf_symbol="ABC.BO", name="ABC", currency="INR")
    db.add(bse); db.flush()
    db.add(PriceDaily(stock_id=bse.id, date=date(2026, 1, 5), open=1, high=1, low=1, close=1, volume=1, source="t")); db.commit()
    assert len(paper._frame(db, "ABC")) == 45
