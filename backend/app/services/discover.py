"""Discover: a market-wide news scan for stocks you do NOT watch yet (India and US).

The news check (news.py) only reads headlines about stocks on your watchlist. This one reads broad market headlines, matches the
company names in them against every listed company, and lists the ones with clearly good news and no bad news. Each candidate
gets a quick chart check so "good news on a falling chart" is visible. It is a list of stocks WORTH A LOOK, never a buy signal:
headlines are noisy and the news is often already in the price. Adding a stock sends it through the same daily pipeline as the rest
(Indian stocks get every step; US stocks get prices and charts only, because the rules, setups and risk steps are built for India).
"""
import csv
import gzip
import io
import json
import logging
import re
import time as _time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Stock
from app.services import news

log = logging.getLogger("candlecost.discover")

CACHE_FILE = Path("data") / "discover.json"              # India
US_CACHE_FILE = Path("data") / "discover_us.json"
INSTRUMENTS_FILE = Path("data") / "upstox_NSE.json.gz"    # India: the instrument list the price source already downloads
US_UNIVERSE_FILE = Path("data") / "us_universe.csv"       # US: S&P 500 list, refreshed weekly
US_UNIVERSE_URL = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"
MAX_AGE_DAYS = 3
MAX_CANDIDATES = 25          # how many get a chart check and a place on the page
MIN_POSITIVE = 2             # at least this many different good headlines

QUERIES = {
    "IN": [
        "NSE stock order win crore",
        "India shares surge record high",
        "India stock brokerage upgrade target price raised",
        "India quarterly results profit jumps shares",
        "NSE company bags order worth crore",
        "India stock buyback bonus issue dividend announced",
        "India shares rally buy rating",
        "India stock expansion approval partnership shares",
    ],
    "US": [
        "US stock surges record high",
        "analyst upgrade raises price target stock",
        "company beats earnings estimates raises guidance shares jump",
        "shares jump after strong quarterly results",
        "stock wins contract billion shares rise",
        "stock buyback dividend increase announced shares",
        "FDA approval shares soar",
        "Nasdaq NYSE stock rallies on upgrade",
    ],
}
FEED_PARAMS = {"IN": {"hl": "en-IN", "gl": "IN", "ceid": "IN:en"}, "US": {"hl": "en-US", "gl": "US", "ceid": "US:en"}}
MIN_SINGLE_WORD = {"IN": 6, "US": 4}
# Single-word company names that are also ordinary words. They are never matched on their own.
COMMON_WORDS = {"federal", "global", "alpha", "century", "trident", "advance", "ganesh", "vision", "supreme", "prime", "india", "national", "universal", "premier",
                "sterling", "emerald", "diamond", "pioneer", "excel", "apex", "classic", "royal", "star", "sun", "indian", "bharat", "hindustan", "state",
                "target", "gap", "block", "best", "match", "snap", "hold", "world", "citizens", "public", "united", "american", "general", "first", "bank",
                "health", "energy", "group", "international", "capital", "financial", "southern", "western", "eastern", "northern", "pacific", "atlantic"}
# Trailing words that describe the business, not the brand: "Palantir Technologies" is called "Palantir" in headlines.
DESCRIPTORS = {"technologies", "technology", "systems", "holdings", "industries", "international", "financial", "realty", "investment", "trust", "properties",
               "pharmaceuticals", "therapeutics", "laboratories", "labs", "resources", "partners", "bancorp", "bancshares", "entertainment", "communications",
               "networks", "solutions", "software", "semiconductor", "semiconductors", "wholesale", "brands", "stores", "products", "services", "enterprises",
               "worldwide", "global", "platforms", "motors", "airlines", "pharma", "biosciences", "biotech", "medical", "healthcare", "insurance", "bank", "banks"}
# Brokerages and banks appear in headlines as the one giving a rating, so a rating headline is not news about them.
BROKERS = {"GS", "MS", "JPM", "BAC", "WFC", "C", "UBS", "BCS", "SCHW", "RJF", "LAZ", "EVR", "PIPR", "HLI", "NDAQ"}
RATING_WORDS = ("target", "upgrade", "downgrade", "rating", "initiates", "reiterates", "overweight", "underweight", "outperform", "analyst", "sees upside",
                "raises", "lifts", "boosts", "cuts", "calls", "picks", "names", "says", "outlook on", "stock calls")
US_NAME_NOISE = re.compile(r"\((?:class [a-z]|[^)]*)\)|\b(inc|corp|corporation|co|company|ltd|plc|group|holdings|holding|incorporated|n\.?v\.?|s\.?a\.?)\b\.?", re.I)
US_OVERRIDES = {
    "META": ["meta"], "GOOGL": ["alphabet", "google"], "BRK-B": ["berkshire hathaway", "berkshire"], "JPM": ["jpmorgan", "jpmorgan chase"],
    "BAC": ["bank of america"], "XOM": ["exxon mobil", "exxon"], "V": ["visa"], "MA": ["mastercard"], "GS": ["goldman sachs"], "DIS": ["disney"],
    "PEP": ["pepsico", "pepsi"], "KO": ["coca-cola", "coca cola"], "LLY": ["eli lilly"], "UNH": ["unitedhealth"], "JNJ": ["johnson & johnson"],
    "AMZN": ["amazon"], "WMT": ["walmart"], "COST": ["costco"], "NFLX": ["netflix"], "TSLA": ["tesla"], "NVDA": ["nvidia"], "AAPL": ["apple"],
    "MSFT": ["microsoft"], "AVGO": ["broadcom"], "ORCL": ["oracle"], "HD": ["home depot"], "PG": ["procter & gamble", "procter and gamble"],
}
FALLBACK_US = {   # used only if the S&P 500 list can be neither downloaded nor read from the last copy
    "AAPL": "Apple Inc.", "MSFT": "Microsoft Corporation", "NVDA": "NVIDIA Corporation", "GOOGL": "Alphabet Inc.", "AMZN": "Amazon.com, Inc.",
    "META": "Meta Platforms, Inc.", "AVGO": "Broadcom Inc.", "TSLA": "Tesla, Inc.", "BRK-B": "Berkshire Hathaway", "LLY": "Eli Lilly and Company",
    "JPM": "JPMorgan Chase & Co.", "V": "Visa Inc.", "WMT": "Walmart Inc.", "XOM": "Exxon Mobil Corporation", "UNH": "UnitedHealth Group",
    "MA": "Mastercard", "COST": "Costco", "ORCL": "Oracle Corporation", "NFLX": "Netflix, Inc.", "HD": "Home Depot", "PG": "Procter & Gamble",
    "JNJ": "Johnson & Johnson", "ABBV": "AbbVie", "BAC": "Bank of America", "KO": "Coca-Cola Company", "AMD": "Advanced Micro Devices",
    "CRM": "Salesforce", "ADBE": "Adobe Inc.", "INTC": "Intel", "DIS": "Walt Disney Company", "PFE": "Pfizer", "NKE": "Nike, Inc.", "BA": "Boeing",
}


def cache_path(market: str) -> Path:
    return CACHE_FILE if market == "IN" else US_CACHE_FILE


# ---------- the list of companies ----------
def universe(path: Path | None = None) -> dict[str, str]:
    """India: symbol -> company name for NSE equities, from the instrument list the price source already downloads."""
    path = path or INSTRUMENTS_FILE
    if not path.exists():
        return {}
    try:
        rows = json.loads(gzip.decompress(path.read_bytes()))
    except (OSError, ValueError):
        return {}
    out = {}
    for r in rows:
        if r.get("segment") == "NSE_EQ" and r.get("instrument_type") == "EQ" and r.get("trading_symbol"):
            name = (r.get("short_name") or r.get("name") or "").strip()
            if name and not re.search(r"\b(etf|bees|gilt|sdl|bond|ncd)\b", name.lower()):
                out[r["trading_symbol"].upper()] = name
    return out


def us_universe(path: Path | None = None, client: httpx.Client | None = None, now: float | None = None) -> dict[str, str]:
    """US: symbol -> company name for the S&P 500, refreshed weekly. Falls back to the last copy, then to a short built-in list."""
    path = path or US_UNIVERSE_FILE
    now = now or _time.time()
    text = None
    if not path.exists() or now - path.stat().st_mtime > 7 * 86400:
        try:
            own = client is None
            c = client or httpx.Client(timeout=15, follow_redirects=True)
            try:
                r = c.get(US_UNIVERSE_URL)
                r.raise_for_status()
                if len(r.content) < 2_000_000 and b"Symbol" in r.content[:200]:
                    text = r.text
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(text, encoding="utf-8")
            finally:
                if own:
                    c.close()
        except (httpx.HTTPError, OSError):
            text = None
    if text is None and path.exists():
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            text = None
    out: dict[str, str] = {}
    if text:
        for row in csv.DictReader(io.StringIO(text)):
            sym, name = (row.get("Symbol") or "").strip().upper().replace(".", "-"), (row.get("Security") or "").strip()
            if sym and name and not re.search(r"\(class [bc]\)", name.lower()):    # one listing per company
                out[sym] = name
    return out or dict(FALLBACK_US)


def universe_for(market: str) -> dict[str, str]:
    return us_universe() if market == "US" else universe()


def _alias(name: str, market: str = "IN") -> str | None:
    """The phrase a headline would use for this company: its name without legal words. Exports truncate long names, so the last word is dropped then."""
    if market == "US":
        cleaned = US_NAME_NOISE.sub(" ", name).replace(",", " ")
        words = cleaned.split()
        while len(words) > 1 and words[-1].lower() in DESCRIPTORS:
            words.pop()
    else:
        words = news.LEGAL_SUFFIX.sub("", name).replace(".", " ").split()
        if len(name) >= 24 and len(words) > 2:
            words = words[:-1]
    phrase = re.sub(r"[^a-z0-9& ]", "", " ".join(words).lower()).strip()
    phrase = re.sub(r"(\s*&)+$", "", phrase).strip()          # "Wells Fargo & Company" leaves a dangling "&"
    if not phrase or (len(phrase.split()) == 1 and (len(phrase) < MIN_SINGLE_WORD[market] or phrase in COMMON_WORDS)):
        return None
    return phrase


def alias_table(uni: dict[str, str], market: str = "IN") -> dict[str, str]:
    """phrase -> symbol. A phrase that two companies share is dropped rather than guessed."""
    table: dict[str, str] = {}
    dup: set[str] = set()
    for sym, name in uni.items():
        phrases = [_alias(name, market)]
        phrases += [a.lower() for a in (news.OVERRIDES.get(sym, []) if market == "IN" else US_OVERRIDES.get(sym, []))]
        for p in dict.fromkeys(x for x in phrases if x):
            if p in COMMON_WORDS:
                continue
            if p in table and table[p] != sym:
                dup.add(p)
            table[p] = sym
    for p in dup:
        table.pop(p, None)
    return table


def match(title: str, table: dict[str, str], tickers: set[str] | None = None) -> list[str]:
    """Symbols of companies named in this headline. A one-word name must start with a capital and the headline must be about markets
    ("price target" is not Target Corporation). A US exchange tag like (NASDAQ: AAPL) is matched directly."""
    low = title.lower()
    found: list[str] = []
    if tickers:
        for t in re.findall(r"\b(?:NASDAQ|NYSE|NYSEARCA)\s*:\s*([A-Z][A-Z.\-]{0,5})\b", title):
            t = t.replace(".", "-")
            if t in tickers and t not in found:
                found.append(t)
    raw = re.findall(r"[A-Za-z0-9&]+", title)
    toks = [t.lower() for t in raw]
    has_finance = any(news._find(low, w) for w in news.FINANCE_WORDS)
    for n in (4, 3, 2, 1):
        for i in range(len(toks) - n + 1):
            phrase = " ".join(toks[i:i + n])
            sym = table.get(phrase)
            if sym and sym not in found and (n > 1 or (has_finance and raw[i][0].isupper())):
                if sym in BROKERS and any(w in low for w in RATING_WORDS):
                    continue                                 # "X jumps as Wells Fargo raises target" is about X
                found.append(sym)
    return found


# ---------- reading the news ----------
def parse(xml_bytes: bytes, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    root = ET.fromstring(xml_bytes)
    out = []
    for it in root.findall("./channel/item"):
        raw = (it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        title = raw[: -len(src) - 3].strip() if src and raw.endswith(" - " + src) else raw
        try:
            when = parsedate_to_datetime(it.findtext("pubDate") or "").astimezone(timezone.utc)
        except (TypeError, ValueError):
            continue
        if title and timedelta(0) - timedelta(hours=6) <= now - when <= timedelta(days=MAX_AGE_DAYS):
            out.append({"title": title[:220], "source": src[:60], "published": when.isoformat(), "url": news._safe_url(it.findtext("link"))})
    return out


def collect(client: httpx.Client, pause: float = 0.6, market: str = "IN") -> tuple[list[dict], list[str]]:
    """All distinct headlines from the broad queries, and the queries that failed."""
    seen, items, failed, streak = set(), [], [], 0
    for q in QUERIES[market]:
        if streak >= 3:                                   # the news source is down: stop asking
            failed.append(q)
            continue
        try:
            r = client.get(news.FEED, params={"q": f"{q} when:3d", **FEED_PARAMS[market]})
            r.raise_for_status()
            if len(r.content) > news.MAX_BYTES:
                raise httpx.HTTPError("news response too large")
            for it in parse(r.content):
                key = re.sub(r"\W+", " ", it["title"].lower()).strip()
                if key not in seen:
                    seen.add(key); items.append(it)
            streak = 0
        except (httpx.HTTPError, ET.ParseError) as e:
            streak += 1; failed.append(q); log.warning("Discover query failed (%s): %s", type(e).__name__, q)
        _time.sleep(pause)
    return items, failed


def rank(items: list[dict], table: dict[str, str], skip: set[str], tickers: set[str] | None = None) -> list[dict]:
    """Group headlines by company. Keep companies with at least MIN_POSITIVE good headlines from different sources and no bad ones."""
    by: dict[str, dict] = {}
    for it in items:
        if news.is_roundup(it["title"]):
            continue
        sc = news.score_headline(it["title"])
        for sym in match(it["title"], table, tickers):
            if sym in skip:
                continue
            by.setdefault(sym, {"pos": [], "neg": [], "all": 0})
            by[sym]["all"] += 1
            if sc["label"] == "pos":
                by[sym]["pos"].append({**it, **sc})
            elif sc["label"] == "neg":
                by[sym]["neg"].append({**it, **sc})
    out = []
    for sym, g in by.items():
        sources = {p["source"] for p in g["pos"] if p["source"]}
        if g["neg"] or len(g["pos"]) < MIN_POSITIVE or len(sources) < 2:
            continue                                      # need good news from two different outlets, and nothing bad
        strength = sum(p["score"] for p in g["pos"]) + len(sources)
        top = sorted(sorted(g["pos"], key=lambda p: p["published"], reverse=True), key=lambda p: -p["score"])[:3]     # strongest first, newest among equals
        out.append({"symbol": sym, "positive": len(g["pos"]), "sources": len(sources), "strength": strength,
                    "headlines": [{"title": p["title"], "source": p["source"], "url": p["url"], "published": p["published"]} for p in top]})
    out.sort(key=lambda r: (-r["strength"], r["symbol"]))
    return out[:MAX_CANDIDATES]


# ---------- the chart check ----------
def chart_check(df: pd.DataFrame | None) -> dict:
    """Five plain trend facts about the price. Not a prediction: it only says whether the chart agrees with the good news."""
    if df is None or len(df) < 210:
        return {"verdict": "unknown", "met": None, "points": [], "note": "Not enough price history to judge the chart."}
    c = df["close"].astype(float).reset_index(drop=True)
    last = float(c.iloc[-1])
    ma50, ma150, ma200 = (float(c.rolling(n).mean().iloc[-1]) for n in (50, 150, 200))
    rising = float(c.rolling(200).mean().iloc[-1]) > float(c.rolling(200).mean().iloc[-22])
    hi, lo = float(c.iloc[-252:].max()), float(c.iloc[-252:].min())
    points = [
        ("Price is above its 150-day and 200-day averages", last > ma150 and last > ma200),
        ("The 200-day average is rising", rising),
        ("Price is above its 50-day average", last > ma50),
        ("Price is within 25% of its 52-week high", last >= 0.75 * hi),
        ("Price is at least 30% above its 52-week low", last >= 1.3 * lo),
    ]
    met = sum(ok for _, ok in points)
    verdict = "agrees" if met >= 4 else "mixed" if met == 3 else "weak"
    note = None
    if last > ma50 * 1.25:
        note = "Already up more than 25% above its 50-day average, so some of the good news may be priced in."
    chg = round((last / float(c.iloc[-2]) - 1) * 100, 2) if len(c) > 1 else None
    month = round((last / float(c.iloc[-22]) - 1) * 100, 1) if len(c) > 22 else None
    return {"verdict": verdict, "met": met, "points": [{"label": l, "ok": bool(ok)} for l, ok in points], "note": note,
            "price": round(last, 2), "change_pct": chg, "month_pct": month, "as_of": str(df["date"].iloc[-1])}


# ---------- cache ----------
def load(market: str = "IN") -> dict | None:
    try:
        return json.loads(cache_path(market).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _save(data: dict, market: str = "IN") -> None:
    path = cache_path(market)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(path)


def is_due(hours: float = 12, now: datetime | None = None, market: str = "IN") -> bool:
    d = load(market)
    if not d:
        return True
    now = now or datetime.now(timezone.utc)
    return now - datetime.fromisoformat(d["generated_at"]) >= timedelta(hours=hours)


def _watched(db: Session, market: str) -> set[str]:
    q = select(Stock.symbol).where(Stock.in_watchlist.is_(True))
    q = q.where(Stock.exchange == "US") if market == "US" else q.where(Stock.exchange != "US")
    return {s.upper() for s in db.scalars(q).all()}


def scan(db: Session, source=None, client: httpx.Client | None = None, now: datetime | None = None, market: str = "IN") -> dict:
    """Run the whole discovery scan for one market and save the result."""
    from app.services.sources import SourceError, get_source
    now = now or datetime.now(timezone.utc)
    uni = universe_for(market)
    if not uni:
        res = {"generated_at": now.isoformat(), "items": [], "headlines": 0, "universe": 0, "failed_queries": [],
               "problem": "The list of NSE companies is not downloaded yet. It arrives with the first price update."}
        _save(res, market)
        return res
    own = client is None
    client = client or httpx.Client(timeout=10, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (compatible; personal-research-app)"})
    try:
        headlines, failed = collect(client, market=market)
    finally:
        if own:
            client.close()
    cands = rank(headlines, alias_table(uni, market), _watched(db, market), set(uni) if market == "US" else None)
    source = source or get_source()
    for c in cands:
        c["name"] = uni.get(c["symbol"], c["symbol"])
        try:
            df = source.fetch(f"{c['symbol']}.NS" if market == "IN" else c["symbol"], date.today() - timedelta(days=430))
        except (SourceError, Exception) as e:            # one stock failing never stops the rest
            log.warning("Discover chart check failed for %s: %s", c["symbol"], type(e).__name__)
            df = None
        c["chart"] = chart_check(df)
    order = {"agrees": 0, "mixed": 1, "unknown": 2, "weak": 3}
    cands.sort(key=lambda c: (order[c["chart"]["verdict"]], -c["strength"], c["symbol"]))   # good news AND a supportive chart first
    res = {"generated_at": now.isoformat(), "items": cands, "headlines": len(headlines), "universe": len(uni), "failed_queries": failed,
           "problem": "The news source could not be reached." if failed and len(failed) == len(QUERIES[market]) else None}
    _save(res, market)
    return res


def current(db: Session, market: str = "IN") -> dict:
    """The saved scan, minus anything you have added to the watchlist since."""
    d = load(market) or {"generated_at": None, "items": [], "headlines": 0, "universe": 0, "failed_queries": [], "problem": None}
    watched = _watched(db, market)
    return {**d, "items": [i for i in d["items"] if i["symbol"] not in watched], "market": market}
