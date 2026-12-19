import gzip
import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pandas as pd
import pytest
from app.services import discover

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)


def rfc(dt):
    return dt.strftime("%a, %d %b %Y %H:%M:%S GMT")


def feed(*items):
    """items: (title, source, hours_ago)"""
    body = "".join(f"<item><title>{t} - {s}</title><source>{s}</source><pubDate>{rfc(NOW - timedelta(hours=h))}</pubDate><link>https://example.com/{i}</link></item>"
                   for i, (t, s, h) in enumerate(items))
    return f'<?xml version="1.0"?><rss><channel>{body}</channel></rss>'.encode()


UNI = {"ZENTECH": "ZENITH TECHNOLOGIES LTD.", "ORBIT": "ORBIT ENGINEERING LIMITED", "TATASTEEL": "TATA STEEL LTD.", "GLOBAL": "GLOBAL LTD", "AAA": "ZENITH TECHNOLOGIES LTD."}
TABLE = discover.alias_table(UNI)


def test_company_names_are_matched_without_legal_words_and_ambiguous_ones_are_dropped():
    assert "zenith technologies" not in TABLE            # two companies share it: never guess
    assert TABLE["orbit engineering"] == "ORBIT"
    assert discover.match("Orbit Engineering bags order worth Rs 500 crore", TABLE) == ["ORBIT"]
    assert discover.match("Weather today is sunny", TABLE) == []
    assert "global" not in TABLE                          # an everyday word alone is never a company


def test_two_good_headlines_from_different_outlets_make_a_candidate():
    items = [{"title": "Orbit Engineering bags order worth Rs 500 crore", "source": "A", "published": NOW.isoformat(), "url": None},
             {"title": "Orbit Engineering shares surge on record profit", "source": "B", "published": NOW.isoformat(), "url": None}]
    out = discover.rank(items, TABLE, skip=set())
    assert [r["symbol"] for r in out] == ["ORBIT"] and out[0]["sources"] == 2
    assert discover.rank(items, TABLE, skip={"ORBIT"}) == []                                 # already on your watchlist
    assert discover.rank(items[:1], TABLE, skip=set()) == []                                  # one headline is not enough
    same = [items[0], {**items[1], "source": "A"}]
    assert discover.rank(same, TABLE, skip=set()) == []                                        # one outlet repeating itself is not enough


def test_any_bad_headline_removes_a_stock_and_roundups_are_ignored():
    good = [{"title": "Orbit Engineering bags order worth Rs 500 crore", "source": s, "published": NOW.isoformat(), "url": None} for s in "AB"]
    bad = {"title": "Orbit Engineering faces SEBI probe", "source": "C", "published": NOW.isoformat(), "url": None}
    assert discover.rank(good + [bad], TABLE, skip=set()) == []
    roundup = {"title": "Stocks to watch: Orbit Engineering, Tata Steel", "source": "D", "published": NOW.isoformat(), "url": None}
    assert discover.rank([roundup, roundup], TABLE, skip=set()) == []


def test_old_headlines_are_dropped():
    xml = feed(("Orbit Engineering shares surge", "A", 5), ("Orbit Engineering shares surge again", "B", 24 * 6))
    assert [i["source"] for i in discover.parse(xml, NOW)] == ["A"]


def bars(trend):
    n = 260
    close = [100 + trend * k for k in range(n)]
    return pd.DataFrame({"date": [date(2026, 1, 1) + timedelta(days=k) for k in range(n)], "open": close, "high": close, "low": close, "close": close, "volume": 1000})


def test_chart_check_agrees_on_an_uptrend_and_is_weak_on_a_downtrend():
    up = discover.chart_check(bars(0.2))
    assert up["verdict"] == "agrees" and up["met"] >= 4
    down = discover.chart_check(bars(-0.2))
    assert down["verdict"] == "weak"
    assert discover.chart_check(bars(0.2).head(50))["verdict"] == "unknown"


class FakeFeed(httpx.Client):
    def __init__(self, xmls):
        super().__init__(transport=httpx.MockTransport(lambda req: httpx.Response(200, content=xmls.pop(0) if xmls else feed())))


class FakeSource:
    name = "fake"

    def fetch(self, sym, start):
        return bars(0.2) if sym.startswith("ORBIT") else bars(-0.2)

    def meta(self, sym):
        from app.services.sources import Meta
        return Meta(name="Orbit Engineering", sector="Industrials", currency="INR")


def write_universe(tmp_path):
    rows = [{"segment": "NSE_EQ", "instrument_type": "EQ", "trading_symbol": s, "name": n} for s, n in UNI.items() if s != "AAA"]
    p = tmp_path / "inst.json.gz"
    p.write_bytes(gzip.compress(json.dumps(rows).encode()))
    return p


def test_full_scan_saves_candidates_with_a_chart_check(authed, tmp_path, monkeypatch):
    from app.db.session import SessionLocal
    monkeypatch.setattr(discover, "INSTRUMENTS_FILE", write_universe(tmp_path))
    monkeypatch.setattr(discover, "_time", type("T", (), {"sleep": staticmethod(lambda s: None)}))
    xml = feed(("Orbit Engineering bags order worth Rs 500 crore", "A", 3), ("Orbit Engineering shares surge on record profit", "B", 4))
    with SessionLocal() as db:
        res = discover.scan(db, source=FakeSource(), client=FakeFeed([xml]), now=NOW)
    assert [i["symbol"] for i in res["items"]] == ["ORBIT"] and res["items"][0]["chart"]["verdict"] == "agrees"
    got = authed.get("/api/v1/discover").json()
    assert got["items"][0]["symbol"] == "ORBIT" and got["items"][0]["headlines"][0]["url"].startswith("https://")


def test_scan_reports_a_dead_news_source_plainly(tmp_path, monkeypatch):
    from app.db.session import SessionLocal
    monkeypatch.setattr(discover, "INSTRUMENTS_FILE", write_universe(tmp_path))
    monkeypatch.setattr(discover, "_time", type("T", (), {"sleep": staticmethod(lambda s: None)}))
    dead = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(503)))
    with SessionLocal() as db:
        res = discover.scan(db, source=FakeSource(), client=dead, now=NOW)
    assert res["items"] == [] and res["problem"] and len(res["failed_queries"]) == len(discover.QUERIES["IN"])


def test_adding_a_discovered_stock_puts_it_on_the_watchlist(authed, tmp_path, monkeypatch):
    from app.main import app
    from app.services.sources import get_source
    monkeypatch.setattr(discover, "INSTRUMENTS_FILE", write_universe(tmp_path))
    app.dependency_overrides[get_source] = lambda: FakeSource()
    r = authed.post("/api/v1/discover/add", json={"symbol": "orbit"})
    assert r.status_code == 201 and r.json()["symbol"] == "ORBIT" and "nine pipeline steps" in r.json()["next"]
    assert "ORBIT" in [s["symbol"] for s in authed.get("/api/v1/stocks").json()]
    assert authed.post("/api/v1/discover/add", json={"symbol": "ORBIT"}).status_code == 409        # already there
    assert authed.post("/api/v1/discover/add", json={"symbol": "NOSUCH"}).status_code == 404       # not an NSE company


def test_discover_needs_login_and_can_be_switched_off(client, authed):
    assert authed.get("/api/v1/discover").json()["items"] == []
    assert authed.post("/api/v1/discover/scan").status_code == 409                                    # DISCOVER_ENABLED=false in tests


# ---------- US ----------
CSV = ("Symbol,Security,GICS Sector,GICS Sub-Industry,Headquarters Location,Date added,CIK,Founded,Exchange\n"
       "AAPL,Apple Inc.,Tech,x,y,z,1,1,Nasdaq\nCOST,Costco,Staples,x,y,z,1,1,Nasdaq\nTGT,Target Corporation,Staples,x,y,z,1,1,NYSE\n"
       "GOOGL,Alphabet Inc. (Class A),Comm,x,y,z,1,1,Nasdaq\nGOOG,Alphabet Inc. (Class C),Comm,x,y,z,1,1,Nasdaq\nBRK.B,Berkshire Hathaway,Fin,x,y,z,1,1,NYSE\n"
       "ORBT,Orbital Systems Corp.,Tech,x,y,z,1,1,Nasdaq\nMETA,Meta Platforms,Comm,x,y,z,1,1,Nasdaq\n")


def us_uni(tmp_path):
    client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, content=CSV.encode())))
    return discover.us_universe(tmp_path / "us.csv", client)


def test_us_company_list_is_read_cleaned_and_cached(tmp_path):
    uni = us_uni(tmp_path)
    assert uni["BRK-B"] == "Berkshire Hathaway" and "GOOG" not in uni and uni["GOOGL"].startswith("Alphabet")     # one listing per company
    dead = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(503)))
    assert discover.us_universe(tmp_path / "us.csv", dead, now=1e12) == uni                                       # a failed refresh keeps the last copy
    assert "AAPL" in discover.us_universe(tmp_path / "missing.csv", dead)                                         # nothing saved: built-in short list


def test_us_headlines_match_the_right_company_and_ignore_everyday_words():
    t = discover.alias_table(UNI_US := {"AAPL": "Apple Inc.", "COST": "Costco Wholesale Corporation", "TGT": "Target Corporation", "META": "Meta Platforms",
                                         "GOOGL": "Alphabet Inc. (Class A)", "ORBT": "Orbital Systems Corp."}, "US")
    m = lambda s: discover.match(s, t, set(UNI_US))                      # noqa: E731
    assert m("Apple shares jump after record iPhone sales") == ["AAPL"]
    assert m("Analysts raise price target on Costco stock") == ["COST"]                 # 'target' here is not Target Corporation
    assert "TGT" not in m("Wall Street lifts its price target for shares of Apple")
    assert m("Target shares fall after earnings") == []                                 # a one-word name this common is never guessed
    assert m("Meta shares rally on ad growth") == ["META"] and m("Alphabet stock hits record high") == ["GOOGL"]
    assert m("Strong quarter lifts Orbital Systems (NASDAQ: ORBT)") == ["ORBT"]         # an exchange tag is exact
    assert m("apple harvest season begins") == []                                       # lower-case word, no market context
    t2 = discover.alias_table({"WFC": "Wells Fargo & Company", "FRT": "Federal Realty Investment Trust", "PLTR": "Palantir Technologies"}, "US")
    assert discover.match("Netskope Stock Jumps 9% as Wells Fargo Raises Target", t2, {"WFC"}) == []        # the broker gives the rating, it is not the news
    assert discover.match("Palo Alto Networks jumps 7.41% after Wells Fargo raises its outlook", t2, {"WFC"}) == []
    assert discover.match("Wells Fargo shares rise after record profit", t2, {"WFC"}) == ["WFC"]            # but its own news still counts
    assert discover.match("Capitol Federal Financial announces special dividend", t2, {"FRT"}) == []        # a shared word is not a match
    assert discover.match("Palantir stock soars on contract win", t2, {"PLTR"}) == ["PLTR"]                 # the business word is dropped


def test_us_scan_is_separate_from_india_and_adds_as_a_us_stock(authed, tmp_path, monkeypatch):
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.sources import get_source
    monkeypatch.setattr(discover, "US_UNIVERSE_FILE", tmp_path / "us.csv")
    (tmp_path / "us.csv").write_text(CSV, encoding="utf-8")
    monkeypatch.setattr(discover, "_time", type("T", (), {"sleep": staticmethod(lambda s: None), "time": staticmethod(lambda: __import__("time").time())}))
    xml = feed(("Orbital Systems stock surges on record profit", "A", 3), ("Orbital Systems shares jump after upgrade", "B", 4))
    with SessionLocal() as db:
        res = discover.scan(db, source=FakeSource(), client=FakeFeed([xml]), now=NOW, market="US")
    assert [i["symbol"] for i in res["items"]] == ["ORBT"]
    assert authed.get("/api/v1/discover?market=US").json()["items"][0]["symbol"] == "ORBT"
    assert authed.get("/api/v1/discover").json()["items"] == []                          # India's list is untouched
    app.dependency_overrides[get_source] = lambda: FakeSource()
    r = authed.post("/api/v1/discover/add", json={"symbol": "orbt", "market": "US"})
    assert r.status_code == 201 and r.json()["exchange"] == "US" and "US stocks get prices and charts only" in r.json()["next"]
    assert authed.get("/api/v1/discover?market=US").json()["items"] == []                # now on the watchlist, so no longer a discovery
    assert authed.post("/api/v1/discover/add", json={"symbol": "NOSUCH", "market": "US"}).status_code == 404
    assert authed.get("/api/v1/discover?market=XX").status_code == 422
