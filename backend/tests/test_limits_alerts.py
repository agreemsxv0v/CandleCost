import logging
from datetime import date, timedelta
from types import SimpleNamespace

import httpx
import pytest
from app.db.models import JournalTrade, PaperTrade, PipelineRun
from app.db.session import SessionLocal
from app.services import alerts, limits

TODAY = date(2026, 12, 18)          # a Friday; the week started on Monday 14 Dec


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


def trade(db, entry=100.0, stop=95.0, shares=100, exit_price=None, exit_date=None, symbol="ABC"):
    db.add(JournalTrade(symbol=symbol, entry_date=TODAY - timedelta(days=3), entry_price=entry, stop=stop, shares=shares, exit_price=exit_price, exit_date=exit_date))
    db.commit()


def test_empty_portfolio_is_fine(db):
    st = limits.portfolio_state(db, TODAY)
    assert not st["blocked"] and all(l["status"] == "ok" for l in st["limits"])


def test_daily_loss_limit_blocks_and_names_the_reason(db):
    trade(db, 100, 95, 1000, exit_price=96, exit_date=TODAY)                       # -4,000 = 2.0% of 2,00,000: exactly the daily limit
    st = limits.portfolio_state(db, TODAY)
    assert st["blocked"] and any("Daily loss" in r for r in st["reasons"])


def test_a_loss_close_to_the_limit_only_warns(db):
    trade(db, 100, 95, 1000, exit_price=96.8, exit_date=TODAY)                     # -3,200 = 1.6%, exactly 80% of the 2% limit
    st = limits.portfolio_state(db, TODAY)
    by = {l["id"]: l for l in st["limits"]}
    assert by["daily_loss"]["status"] == "warn" and not st["blocked"]


def test_weekly_window_starts_monday_and_gains_do_not_hide_nothing_else(db):
    trade(db, 100, 95, 2000, exit_price=98, exit_date=date(2026, 12, 14), symbol="A")   # Monday: -4,000
    trade(db, 100, 95, 2000, exit_price=98, exit_date=date(2026, 12, 15), symbol="B")   # -4,000 -> 8,000 = 4% of capital
    trade(db, 100, 95, 2000, exit_price=98, exit_date=date(2026, 12, 11), symbol="C")   # last week: ignored
    by = {l["id"]: l for l in limits.portfolio_state(db, TODAY)["limits"]}
    assert by["weekly_loss"]["amount"] == 8000 and by["weekly_loss"]["status"] == "hit"


def test_cooling_off_after_two_losses_in_a_row(db):
    trade(db, 100, 95, 10, exit_price=99, exit_date=TODAY - timedelta(days=2), symbol="A")
    trade(db, 100, 95, 10, exit_price=99, exit_date=TODAY - timedelta(days=1), symbol="B")
    st = limits.portfolio_state(db, TODAY)
    assert st["cooling_off"] and st["blocked"] and any("Cooling-off" in r for r in st["reasons"])


def test_position_and_exposure_checks_for_the_planner(db):
    for i in range(5):
        trade(db, 100, 95, 100, symbol=f"S{i}")                                    # 5 open positions, 50,000 in total
    checks = {c[0]: c for c in limits.trade_checks(db, 80000)}
    assert checks["Within your open-position limit"][1] == "fail"
    assert checks["Total money in positions stays within the limit"][1] == "fail"   # 1,30,000 = 65% > 60%
    assert checks["No loss limit or cooling-off is active"][1] == "ok"


# ---- alerts ----

def fake_cfg(token="SECRET123", chat="42"):
    return SimpleNamespace(telegram_bot_token=token, telegram_chat_id=chat)


def test_events_include_closed_paper_trades_and_limit_pause(db):
    db.add(PaperTrade(symbol="ABC", signal_date=TODAY - timedelta(days=5), atr=2, status="closed", exit_reason="stop", exit_date=TODAY, entry_price=100, exit_price=96,
                      stop=96, target=108, shares=10, r_multiple=-1.1, pnl=-45, days=3))
    trade(db, 100, 95, 1000, exit_price=96, exit_date=TODAY)
    ev = alerts.build_events(db, TODAY)
    titles = [e["title"] for e in ev]
    assert "Paper trade ABC hit its stop" in titles and "Pause trading today" in titles
    assert ev[0]["level"] == "critical"                                            # most serious first


def test_open_trade_near_its_stop_is_flagged(db, monkeypatch):
    trade(db, 100, 95, 10, symbol="ABC")
    monkeypatch.setattr(alerts, "_last_close", lambda d, s: 95.8)                  # 0.8% above the stop
    assert any("close to its stop" in e["title"] for e in alerts.build_events(db, TODAY))
    monkeypatch.setattr(alerts, "_last_close", lambda d, s: 99.0)                  # 4% above: quiet
    assert not any("close to its stop" in e["title"] for e in alerts.build_events(db, TODAY))


def test_failed_update_is_reported(db):
    db.add(PipelineRun(trigger="nightly", status="failed", failed="TCS")); db.commit()
    assert any("price update" in e["title"] for e in alerts.build_events(db, TODAY))


def test_nothing_is_sent_without_telegram_settings(db, monkeypatch):
    monkeypatch.setattr(alerts, "get_settings", lambda: fake_cfg("", ""))
    assert alerts.notify(db, today=TODAY) == {"configured": False, "sent": 0}


def test_each_event_is_sent_once_and_old_ones_are_not_pushed(db, monkeypatch, tmp_path):
    monkeypatch.setattr(alerts, "SENT_FILE", tmp_path / "sent.json")
    monkeypatch.setattr(alerts, "get_settings", lambda: fake_cfg())
    trade(db, 100, 95, 1000, exit_price=96, exit_date=TODAY)                       # makes a "pause trading" event dated today
    db.add(PaperTrade(symbol="OLD", signal_date=TODAY - timedelta(days=9), atr=2, status="closed", exit_reason="target", exit_date=TODAY - timedelta(days=3),
                      entry_price=100, exit_price=108, stop=96, target=108, shares=10, r_multiple=1.9, pnl=70, days=3)); db.commit()
    sent = []
    monkeypatch.setattr(alerts.httpx, "post", lambda url, json, timeout: sent.append((url, json)) or SimpleNamespace(status_code=200))
    r1 = alerts.notify(db, today=TODAY); r2 = alerts.notify(db, today=TODAY)
    assert r1["sent"] >= 1 and r2["sent"] == 0                                     # second run: nothing new
    assert all("OLD" not in j["text"] for _, j in sent)                            # 3 days old: shown in the app, not pushed
    assert all(j["chat_id"] == "42" for _, j in sent)


def test_a_telegram_failure_never_logs_the_token(db, monkeypatch, caplog):
    monkeypatch.setattr(alerts, "get_settings", lambda: fake_cfg("SECRET123", "42"))
    def boom(url, json, timeout):
        raise httpx.ConnectError(f"failed for {url}")
    monkeypatch.setattr(alerts.httpx, "post", boom)
    with caplog.at_level(logging.DEBUG):
        assert alerts.send_telegram("hi") is False
    assert "SECRET123" not in caplog.text


def test_brief_and_limits_endpoints_need_login_and_have_the_right_shape(authed):
    r = authed.get("/api/v1/limits")
    assert r.status_code == 200 and {"limits", "blocked", "reasons"} <= set(r.json())
    assert authed.post("/api/v1/alerts/test").status_code == 400                    # Telegram not set up in tests
    authed.headers["Authorization"] = "Bearer garbage"
    assert authed.get("/api/v1/limits").status_code == 401 and authed.get("/api/v1/brief").status_code == 401


def test_several_new_events_go_out_as_one_message(db, monkeypatch, tmp_path):
    monkeypatch.setattr(alerts, "SENT_FILE", tmp_path / "sent.json")
    monkeypatch.setattr(alerts, "get_settings", lambda: fake_cfg())
    trade(db, 100, 95, 1000, exit_price=96, exit_date=TODAY)                       # pause-trading event
    db.add(PipelineRun(trigger="nightly", status="failed", failed="TCS")); db.commit()    # plus a failed-update event
    posts = []
    monkeypatch.setattr(alerts.httpx, "post", lambda url, json, timeout: posts.append(json) or SimpleNamespace(status_code=200))
    r = alerts.notify(db, today=TODAY)
    assert len(posts) == 1 and r["sent"] >= 2                                      # one Telegram message, several alerts in it
    assert "Pause trading today" in posts[0]["text"] and "price update" in posts[0]["text"]
    assert posts[0]["text"].index("Pause trading") < posts[0]["text"].index("price update")     # most serious first
    assert alerts.notify(db, today=TODAY)["sent"] == 0 and len(posts) == 1           # nothing repeated


def test_a_failed_send_is_retried_next_time(db, monkeypatch, tmp_path):
    monkeypatch.setattr(alerts, "SENT_FILE", tmp_path / "sent.json")
    monkeypatch.setattr(alerts, "get_settings", lambda: fake_cfg())
    trade(db, 100, 95, 1000, exit_price=96, exit_date=TODAY)
    monkeypatch.setattr(alerts, "send_telegram", lambda text: False)
    assert alerts.notify(db, today=TODAY)["sent"] == 0
    monkeypatch.setattr(alerts, "send_telegram", lambda text: True)
    assert alerts.notify(db, today=TODAY)["sent"] >= 1                             # not marked as sent when Telegram refused
