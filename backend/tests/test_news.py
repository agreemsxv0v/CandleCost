import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
from app.db.models import JournalTrade, Stock
from app.db.session import SessionLocal
from app.services import alerts, news

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)


def rss(*items):
    body = "".join(f"<item><title>{t}</title><link>{link}</link><pubDate>{when}</pubDate><source>{src}</source></item>" for t, link, when, src in items)
    return f"<?xml version='1.0'?><rss><channel>{body}</channel></rss>".encode()


def d(hours_ago):
    return (NOW - timedelta(hours=hours_ago)).strftime("%a, %d %b %Y %H:%M:%S GMT")


def test_scores_plain_good_and_bad_headlines():
    assert news.score_headline("SEBI probe into promoter fraud")["label"] == "neg"
    assert news.score_headline("Brokerage upgrade, target raised after record profit")["score"] == 3
    assert news.score_headline("Company opens new office")["label"] == "neutral"


def test_words_must_match_whole_words():
    assert news.score_headline("Axis Bank shares steady")["label"] == "neutral"        # "ban" is inside "Bank"
    assert news.score_headline("Stock gets a boost")["score"] == 0


def test_cleared_and_questions_are_not_bad_news():
    assert news.score_headline("Company clears SEBI probe, denies fraud")["label"] != "neg"
    assert news.score_headline("Will the share crash after the fraud report?")["score"] == 0


def test_feed_parsing_filters_dedupes_and_cleans():
    xml = rss(
        ("Infosys wins order worth Rs 500 crore - Mint", "https://example.com/a", d(5), "Mint"),
        ("Infosys wins order worth Rs 500 crore - Other", "https://example.com/b", d(6), "Other"),         # duplicate title
        ("Infosys shares fall after downgrade", "javascript:alert(1)", d(3), ""),                       # unsafe link must be dropped
        ("Infosys old story about a probe", "https://example.com/c", d(24 * 9), ""),                    # too old
        ("Wipro shares jump", "https://example.com/d", d(2), ""),                                       # not about Infosys
        ("Stocks to watch today: Infosys, TCS, Wipro", "https://example.com/e", d(1), ""),              # roundup
    )
    items = news.parse_feed(xml, "INFY", "Infosys Limited", NOW)
    titles = [i["title"] for i in items]
    assert "Infosys wins order worth Rs 500 crore" in titles and titles.count("Infosys wins order worth Rs 500 crore") == 1
    assert not any("Wipro shares jump" in t or "old story" in t for t in titles)
    down = next(i for i in items if "downgrade" in i["title"])
    assert down["url"] is None and down["label"] == "neg"
    assert next(i for i in items if i["roundup"])["score"] == 0


def test_one_word_names_need_market_context():
    xml = rss(("Stoke-on-Trent woman raises funds for winter care", "https://x.com/1", d(2), ""), ("Trent shares jump after strong quarter", "https://x.com/2", d(2), ""),
              ("Trent Williams talks about the game", "https://x.com/3", d(2), ""))
    assert [i["title"] for i in news.parse_feed(xml, "TRENT", "Trent Limited", NOW)] == ["Trent shares jump after strong quarter"]


def test_unreadable_name_falls_back_to_overrides():
    xml = rss(("Nestle India falls on weak demand", "https://x.com/1", d(2), ""))
    assert len(news.parse_feed(xml, "NESTLEIND", "Nestl\ufffd India Limited", NOW)) == 1


def item(score, label, roundup=False):
    return {"title": "t", "score": score, "label": label, "roundup": roundup}


def test_flags():
    assert news.summarize([])["flag"] == "quiet"
    assert news.summarize([item(-2, "neg")])["flag"] == "caution"                                   # one strong negative is enough
    assert news.summarize([item(-1, "neg")])["flag"] == "quiet"                                     # one mild one is not
    assert news.summarize([item(-1, "neg")] * 3)["flag"] == "caution"
    assert news.summarize([item(2, "pos"), item(1, "pos")])["flag"] == "good"
    assert news.summarize([item(2, "pos"), item(-1, "neg")])["flag"] == "mixed"
    assert news.summarize([item(-3, "neg", roundup=True)])["flag"] == "quiet"                       # roundups never count


@pytest.fixture
def stocks(authed):
    for sym in ("TCS", "INFY"):
        authed.post("/api/v1/stocks", json={"symbol": sym, "exchange": "NSE"})
    return authed


def client_for(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_refresh_caches_skips_fresh_and_survives_failures(stocks, monkeypatch):
    monkeypatch.setattr(news, "_time", type("T", (), {"sleep": staticmethod(lambda s: None)}))
    calls = []

    def handler(req):
        calls.append(req.url.params["q"])
        if "Infosys" in req.url.params["q"] or "INFY" in req.url.params["q"]:
            return httpx.Response(503)
        return httpx.Response(200, content=rss(("TCS shares fall after fraud probe", "https://x.com/1", d(1), "")))
    with SessionLocal() as db:
        names = {s.symbol: s.name for s in db.query(Stock).all()}
        r = news.refresh(db, ["TCS", "INFY"], client=client_for(handler), pause=0)
        assert r["ok"] == 1 and r["failed"] == ["INFY"]
        assert news.flag_for("TCS")["flag"] == "caution" and news.flag_for("INFY") is None
        n = len(calls)
        r2 = news.refresh(db, ["TCS"], client=client_for(handler), pause=0)
        assert r2["skipped"] == 1 and len(calls) == n                                         # fresh cache: no new request
    assert names["TCS"]


def test_a_dead_source_is_not_hammered(stocks, monkeypatch):
    monkeypatch.setattr(news, "_time", type("T", (), {"sleep": staticmethod(lambda s: None)}))
    calls = []
    with SessionLocal() as db:
        for i in range(6):
            db.add(Stock(symbol=f"S{i}", exchange="NSE", yf_symbol=f"S{i}.NS", name=f"Stock {i}", currency="INR", in_watchlist=True))
        db.commit()
        r = news.refresh(db, [f"S{i}" for i in range(6)], client=client_for(lambda req: calls.append(1) or httpx.Response(500)), pause=0)
    assert len(r["failed"]) == 6 and len(calls) <= 8                                              # 3 stocks x 2 tries, then it stops


def test_endpoint_returns_cache_and_needs_login(stocks):
    news._save({"TCS": {"fetched_at": datetime.now(timezone.utc).isoformat(),
                        "items": news.parse_feed(rss(("TCS shares fall after fraud probe", "https://x.com/1", d(1), "Mint")), "TCS", "Tata Consultancy Services Limited")}})
    r = stocks.get("/api/v1/news/TCS").json()
    assert r["summary"]["flag"] == "caution" and r["items"][0]["source"] == "Mint" and r["enabled"] is False
    assert stocks.get("/api/v1/news/NOPE").status_code == 404
    stocks.headers["Authorization"] = "Bearer garbage"
    assert stocks.get("/api/v1/news/TCS").status_code == 401


def cache_caution(symbol):
    news._save({symbol: {"fetched_at": datetime.now(timezone.utc).isoformat(), "items": [
        {"title": f"{symbol} faces fraud probe", "score": -3, "label": "neg", "roundup": False, "tags": ["fraud"], "source": "", "published": NOW.isoformat(), "url": None}]}})


def test_planner_warns_but_never_blocks_on_bad_news(stocks):
    body = {"symbol": "TCS", "entry": 100, "stop": 95}
    ok = stocks.post("/api/v1/planner/check", json=body).json()
    cache_caution("TCS")
    bad = stocks.post("/api/v1/planner/check", json=body).json()
    lab = "No worrying headlines in the last 3 days"
    assert next(c for c in ok["checks"] if c["label"] == lab)["level"] == "ok"
    c = next(c for c in bad["checks"] if c["label"] == lab)
    assert c["level"] == "warn" and "fraud" in c["detail"] and "not a prediction" in c["detail"]


def test_alert_for_negative_news_on_an_open_trade(stocks):
    with SessionLocal() as db:
        db.add(JournalTrade(symbol="TCS", entry_date=date(2026, 12, 17), entry_price=100, stop=95, shares=10)); db.commit()
        assert not any("Negative news" in e["title"] for e in alerts.build_events(db, date(2026, 12, 18)))
        cache_caution("TCS")
        ev = alerts.build_events(db, date(2026, 12, 18))
    e = next(e for e in ev if "Negative news" in e["title"])
    assert e["level"] == "warn" and "TCS" in e["title"]


def test_pipeline_news_stage_is_a_flag_only(stocks, monkeypatch):
    from app.services import pipeline
    monkeypatch.setenv("NEWS_ENABLED", "true")
    from app.config import get_settings
    get_settings.cache_clear()
    try:
        monkeypatch.setattr(news, "refresh", lambda db, syms, hours=6, **k: {"ok": 0, "failed": ["TCS"], "skipped": 0})
        monkeypatch.setattr(news, "watch_symbols", lambda db, scan=None: ["TCS"])
        status, detail = pipeline.stage_news({})
        assert status == "degraded" and "TCS" in detail
        assert "news" not in pipeline.ESSENTIAL                                                # a news outage can never hide buy ideas
    finally:
        get_settings.cache_clear()
