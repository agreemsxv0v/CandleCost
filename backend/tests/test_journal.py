T = {"symbol": "tcs", "entry_date": "2026-12-01", "entry_price": 100, "stop": 95, "shares": 10, "emotion": "Calm", "followed_plan": True}


def test_trade_lifecycle_and_stats(authed):
    authed.post("/api/v1/stocks", json={"symbol": "TCS", "exchange": "NSE"})  # the journal only takes stocks on your watchlist
    a = authed.post("/api/v1/journal", json=T).json()
    assert a["symbol"] == "TCS" and a["status"] == "open" and a["r"] is None
    closed = authed.patch(f"/api/v1/journal/{a['id']}", json={"exit_date": "2026-12-08", "exit_price": 110}).json()
    assert closed["r"] == 2.0 and closed["pnl"] == 100 and closed["status"] == "closed"
    b = authed.post("/api/v1/journal", json={**T, "emotion": "FOMO", "followed_plan": False, "mistakes": ["Chasing"]}).json()
    authed.patch(f"/api/v1/journal/{b['id']}", json={"exit_date": "2026-12-09", "exit_price": 95})
    s = authed.get("/api/v1/journal").json()["stats"]
    assert s["closed"] == 2 and s["avg_r_followed"] == 2.0 and s["avg_r_broken"] == -1.0 and s["plan_followed_pct"] == 50 and s["win_rate"] == 50
    assert {e["emotion"] for e in s["by_emotion"]} == {"Calm", "FOMO"} and s["cooling_off"] is False


def test_cooling_off_after_two_losses(authed):
    authed.post("/api/v1/stocks", json={"symbol": "TCS", "exchange": "NSE"})  # the journal only takes stocks on your watchlist
    for d in ("2026-12-02", "2026-12-03"):
        t = authed.post("/api/v1/journal", json=T).json()
        authed.patch(f"/api/v1/journal/{t['id']}", json={"exit_date": d, "exit_price": 94})
    assert authed.get("/api/v1/journal").json()["stats"]["cooling_off"] is True


def test_validation_and_delete(authed):
    authed.post("/api/v1/stocks", json={"symbol": "TCS", "exchange": "NSE"})  # the journal only takes stocks on your watchlist
    assert authed.post("/api/v1/journal", json={**T, "stop": 105}).status_code == 422
    assert authed.post("/api/v1/journal", json={**T, "mistakes": ["Nonsense"]}).status_code == 422
    t = authed.post("/api/v1/journal", json=T).json()
    assert authed.patch(f"/api/v1/journal/{t['id']}", json={"exit_price": 101}).status_code == 422  # price without date
    assert authed.patch(f"/api/v1/journal/{t['id']}", json={"exit_date": "2026-11-01", "exit_price": 101}).status_code == 422  # before entry
    assert authed.delete(f"/api/v1/journal/{t['id']}").status_code == 204
    assert authed.delete(f"/api/v1/journal/{t['id']}").status_code == 404
    assert authed.get("/api/v1/journal").json()["stats"]["total"] == 0


def test_rejects_future_weekend_unknown_and_us_trades(authed):
    from datetime import date, timedelta
    from app.services.limits import today_ist
    authed.post("/api/v1/stocks", json={"symbol": "TCS", "exchange": "NSE"})
    authed.post("/api/v1/stocks", json={"symbol": "AAPL", "exchange": "US"})
    tomorrow = today_ist() + timedelta(days=1)
    assert authed.post("/api/v1/journal", json={**T, "entry_date": str(tomorrow)}).status_code == 422       # future entry
    assert authed.post("/api/v1/journal", json={**T, "entry_date": "2026-12-12"}).status_code == 422        # a Saturday
    assert authed.post("/api/v1/journal", json={**T, "symbol": "NOPE"}).status_code == 422                  # not on the watchlist
    assert authed.post("/api/v1/journal", json={**T, "symbol": "AAPL"}).status_code == 422                  # dollars must not be added to rupee limits
    t = authed.post("/api/v1/journal", json=T).json()
    assert authed.patch(f"/api/v1/journal/{t['id']}", json={"exit_date": str(tomorrow), "exit_price": 101}).status_code == 422
    assert authed.patch(f"/api/v1/journal/{t['id']}", json={"exit_date": "2026-12-13", "exit_price": 101}).status_code == 422  # a Sunday
    assert authed.get("/api/v1/limits").json()["limits"][2]["amount"] == 1                                  # only the one good trade counts as open
