"""News check: a caution flag from recent headlines. It is a flag, NOT a prediction.

Headlines come from Google News' free RSS search (no account, no key). Each headline gets a crude score from a plain word list
(for example "fraud", "probe", "downgrade", "resigns" count against a stock; "upgrade", "record profit", "buyback" count for it).
The result is shown next to a stock as Negative / Positive / Mixed / Quiet. It never changes the rules, the setups, the risk card
or the model. It only tells you to go and read the story before acting.

Honest limits: a word list cannot read sarcasm, context or numbers; headlines can be wrong; free RSS only covers the last few days,
so there is no way to back-test whether news flags would have helped. Treat a flag as "look here", nothing more.
"""
import json
import logging
import re
import time as _time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Stock

log = logging.getLogger("candlecast.news")
CACHE_FILE = Path("data") / "news.json"
FEED = "https://news.google.com/rss/search"
MAX_BYTES = 1_500_000
KEEP_DAYS = 4
MAX_ITEMS = 12

# word -> weight. Matched as whole words/phrases in the lower-cased headline.
NEGATIVE = {
    "fraud": 2, "scam": 2, "probe": 2, "raid": 2, "raided": 2, "searches": 1, "sebi order": 2, "sebi notice": 2, "sebi bars": 2, "show-cause": 2,
    "show cause": 2, "summons": 2, "cbi": 2, "default": 2, "defaults": 2, "insolvency": 2, "bankruptcy": 2, "nclt": 1, "downgrade": 2, "downgraded": 2,
    "downgrades": 2, "resigns": 2, "resignation": 2, "quits": 2, "steps down": 2, "profit warning": 2, "plunge": 2, "plunges": 2, "crash": 2, "crashes": 2,
    "tumbles": 2, "tumble": 2, "slumps": 2, "slump": 2, "tanks": 2, "penalty": 2, "fined": 2, "fine": 1, "recall": 2, "banned": 2, "ban": 2, "lawsuit": 2,
    "short seller": 2, "short-seller": 2, "hindenburg": 2, "delisting": 2, "cyber attack": 2, "data breach": 2, "layoffs": 2, "job cuts": 2, "misses estimates": 2,
    "profit falls": 2, "profit drops": 2, "profit declines": 2, "net loss": 2, "loss widens": 2, "cuts guidance": 2, "target cut": 2, "cuts target": 2, "sell rating": 2,
    "low": 1, "lowest": 1, "falls": 1, "fall": 1, "fell": 1, "dips": 1, "dip": 1, "sinks": 1, "drops": 1, "declines": 1, "slips": 1, "weak": 1, "concern": 1, "concerns": 1, "worry": 1, "worries": 1, "risk": 1,
    "pressure": 1, "selloff": 1, "sell-off": 1, "slowdown": 1, "headwinds": 1, "volatile": 1, "loses": 1, "lose": 1, "cut": 1, "cuts": 1,
}
POSITIVE = {
    "upgrade": 2, "upgraded": 2, "upgrades": 2, "record profit": 2, "record high": 2, "beats estimates": 2, "bags order": 2, "wins order": 2, "order win": 2,
    "buyback": 2, "special dividend": 2, "bonus issue": 2, "surges": 2, "surge": 2, "jumps": 2, "rallies": 2, "soars": 2, "profit rises": 2, "profit jumps": 2,
    "profit surges": 2, "raises guidance": 2, "target raised": 2, "raises target": 2, "buy rating": 2, "outperform": 2,
    "gains": 1, "gain": 1, "rises": 1, "rise": 1, "rose": 1, "climbs": 1, "advances": 1, "dividend": 1, "order worth": 1, "approval": 1, "approved": 1, "growth": 1, "strong": 1, "expansion": 1, "partnership": 1,
    "launches": 1, "wins": 1, "profit": 1,
}
# These cancel the negative words in the same headline ("clears probe", "denies fraud").
CANCEL_NEGATIVE = ("clean chit", "clears", "cleared", "dismisses", "dismissed", "denies", "denied", "no evidence", "relief", "not guilty", "rejects allegations")
ROUNDUP = ("stocks to watch", "stocks radar", "stocks in news", "stocks in focus", "buzzing stocks", "top gainers", "top losers", "market wrap", "sensex today",
           "nifty today", "stock price, news, quote", "share price today", "stocks to buy", "stocks to sell", "live updates",
           "outperforms", "underperforms", "stock forecasts", "trader analysis", "stocks showing", "rsi trending")   # auto-written daily price recaps
LEGAL_SUFFIX = re.compile(r"\b(limited|ltd\.?|inc\.?|corporation of india|corporation|company)\b\.?", re.I)


def _find(text: str, word: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", text) is not None


def score_headline(title: str) -> dict:
    """Crude word-list score for one headline: -3 (bad) to +3 (good), with the matched words."""
    t = title.lower()
    neg = [(w, v) for w, v in NEGATIVE.items() if _find(t, w)]
    pos = [(w, v) for w, v in POSITIVE.items() if _find(t, w)]
    if any(_find(t, w) for w in CANCEL_NEGATIVE):
        neg = []
    score = max(-3, min(3, sum(v for _, v in pos) - sum(v for _, v in neg)))
    if t.rstrip().endswith("?") or "? " in t:             # a question is speculation, not news
        score = 0
    label = "neg" if score <= -1 else "pos" if score >= 1 else "neutral"
    return {"score": score, "label": label, "tags": [w for w, _ in neg + pos][:4]}


def is_roundup(title: str) -> bool:
    t = title.lower()
    return any(p in t for p in ROUNDUP)


FINANCE_WORDS = ("stock", "stocks", "share", "shares", "nse", "bse", "nifty", "sensex", "q1", "q2", "q3", "q4", "results", "profit", "revenue", "dividend",
                 "target", "rating", "brokerage", "ipo", "market cap", "crore", "earnings", "bonus", "buyback", "analyst", "order", "stake", "sebi", "fii")
# Names the feed spells differently from the stored company name, or that were stored with a broken character.
OVERRIDES = {"NESTLEIND": ["nestle india", "nestlé india"], "LT": ["larsen & toubro", "larsen and toubro", "l&t"], "TITAN": ["titan company", "titan co"], "M&M": ["mahindra & mahindra", "mahindra and mahindra", "m&m"],
             "ETERNAL": ["eternal", "zomato"], "SBIN": ["state bank of india", "sbi"]}
SEARCH_OVERRIDES = {"NESTLEIND": "Nestle India", "LT": "Larsen & Toubro", "M&M": "Mahindra & Mahindra", "TITAN": "Titan Company"}


def needs_finance_context(symbol: str, name: str | None) -> bool:
    """A one-word name (Trent, ITC, Eternal, Titan) also means other things, so its headlines must read like market news."""
    if symbol in OVERRIDES and len(OVERRIDES[symbol]) > 1 and symbol not in ("ETERNAL",):
        return False
    base = search_name(symbol, name)
    return len(base.split()) == 1


def aliases(symbol: str, name: str | None) -> list[str]:
    """Ways the company may be named in a headline."""
    if symbol in OVERRIDES:
        return OVERRIDES[symbol]
    if not name or "\ufffd" in name:
        return [symbol.lower()]
    clean = re.sub(r"\s+", " ", LEGAL_SUFFIX.sub("", name)).strip(" .,")
    words = clean.split()
    out = {clean.lower()}
    if len(words) >= 3:
        out.add(" ".join(words[:2]).lower())
    if len(symbol) >= 3:
        out.add(symbol.lower())
    return sorted(out, key=len, reverse=True)


def search_name(symbol: str, name: str | None) -> str:
    if symbol in SEARCH_OVERRIDES:
        return SEARCH_OVERRIDES[symbol]
    if not name or "\ufffd" in name:
        return symbol
    return re.sub(r"\s+", " ", LEGAL_SUFFIX.sub("", name)).strip(" .,") or symbol


def _safe_url(u: str | None) -> str | None:
    return u if u and urllib.parse.urlparse(u).scheme in ("http", "https") else None


def parse_feed(xml_bytes: bytes, symbol: str, name: str | None, now: datetime | None = None) -> list[dict]:
    """Headlines about this company from one RSS document, newest first, deduplicated and scored."""
    now = now or datetime.now(timezone.utc)
    root = ET.fromstring(xml_bytes)
    names, seen, items = aliases(symbol, name), set(), []
    strict = needs_finance_context(symbol, name)
    for it in root.findall("./channel/item"):
        raw = (it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        title = raw[: -len(src) - 3].strip() if src and raw.endswith(" - " + src) else raw
        key = re.sub(r"\W+", " ", title.lower()).strip()
        if not title or key in seen:
            continue
        try:
            when = parsedate_to_datetime(it.findtext("pubDate") or "").astimezone(timezone.utc)
        except (TypeError, ValueError):
            continue
        if now - when > timedelta(days=KEEP_DAYS) or when - now > timedelta(hours=6):
            continue
        low = title.lower()
        if not any(_find(low, n) for n in names):              # not about this company
            continue
        if strict and not any(_find(low, w) for w in FINANCE_WORDS):    # same word, different subject (a town, a footballer, a tax term)
            continue
        seen.add(key)
        roundup = is_roundup(title)
        sc = {"score": 0, "label": "neutral", "tags": []} if roundup else score_headline(title)
        items.append({"title": title[:220], "source": src[:60], "published": when.isoformat(), "url": _safe_url(it.findtext("link")),
                      "roundup": roundup, **sc})
    items.sort(key=lambda i: i["published"], reverse=True)
    return items[:MAX_ITEMS]


def summarize(items: list[dict]) -> dict:
    """One flag from a stock's headlines. Roundups ("stocks to watch") never count."""
    real = [i for i in items if not i["roundup"]]
    neg = [i for i in real if i["label"] == "neg"]
    pos = [i for i in real if i["label"] == "pos"]
    strong_neg = any(i["score"] <= -2 for i in neg)
    if strong_neg or (len(neg) >= 3 and len(neg) > len(pos)):
        flag = "caution"
    elif neg and pos and any(abs(i["score"]) >= 2 for i in neg + pos):
        flag = "mixed"
    elif len(pos) >= 2 and not neg:
        flag = "good"
    elif not real:
        flag = "quiet"
    else:
        flag = "quiet"                                   # a single mild negative word is not a flag
    top = sorted(neg, key=lambda i: i["score"])[:2] if flag == "caution" else sorted(pos, key=lambda i: -i["score"])[:2] if flag == "good" else []
    return {"flag": flag, "headlines": len(real), "negative": len(neg), "positive": len(pos), "top": [i["title"] for i in top]}


# ---------- cache ----------
def _load() -> dict:
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(data: dict) -> None:
    try:
        CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = CACHE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        tmp.replace(CACHE_FILE)
    except OSError:
        log.warning("Could not save the news cache")


def cached(symbol: str) -> dict | None:
    return _load().get(symbol.upper())


def flag_for(symbol: str) -> dict | None:
    """The cached flag for a stock (no network). None when it has never been checked."""
    c = cached(symbol)
    if not c:
        return None
    return {**summarize(c["items"]), "checked_at": c["fetched_at"]}


def flags_for(symbols: list[str]) -> dict[str, dict | None]:
    cache = _load()
    return {s: ({**summarize(cache[s.upper()]["items"]), "checked_at": cache[s.upper()]["fetched_at"]} if s.upper() in cache else None) for s in symbols}


def is_fresh(entry: dict | None, hours: float, now: datetime | None = None) -> bool:
    if not entry:
        return False
    now = now or datetime.now(timezone.utc)
    return now - datetime.fromisoformat(entry["fetched_at"]) < timedelta(hours=hours)


def fetch(client: httpx.Client, symbol: str, name: str | None) -> list[dict]:
    """One search request for one company. Raises httpx.HTTPError on a network or server problem."""
    q = f'"{search_name(symbol, name)}" (shares OR stock OR NSE OR earnings) when:3d'
    r = client.get(FEED, params={"q": q, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
    r.raise_for_status()
    if len(r.content) > MAX_BYTES:
        raise httpx.HTTPError("news response too large")
    return parse_feed(r.content, symbol, name)


def refresh(db: Session, symbols: list[str], hours: float = 6, force: bool = False, client: httpx.Client | None = None, pause: float = 0.6) -> dict:
    """Update the cached headlines for these stocks (skipping fresh ones). One failing stock never stops the others."""
    from app.config import get_settings
    cfg = get_settings()
    cache, ok, failed, skipped, streak = _load(), 0, [], 0, 0
    own = client is None
    client = client or httpx.Client(timeout=10, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (compatible; personal-research-app)"})
    try:
        for sym in dict.fromkeys(s.upper() for s in symbols):
            if not force and is_fresh(cache.get(sym), hours):
                skipped += 1
                continue
            stock = db.scalar(select(Stock).where(Stock.symbol == sym).limit(1))
            if stock is None:
                continue
            if streak >= 3:                                  # the source is down: do not hammer it, report the rest as failed
                failed.append(sym)
                continue
            last_err = None
            for attempt in range(1, 3):
                try:
                    cache[sym] = {"fetched_at": datetime.now(timezone.utc).isoformat(), "items": fetch(client, sym, stock.name)}
                    ok += 1; last_err = None
                    break
                except (httpx.HTTPError, ET.ParseError) as e:
                    last_err = type(e).__name__
                    if attempt < 2:
                        _time.sleep(min(cfg.pipeline_retry_delay_s, 5))
            streak = streak + 1 if last_err else 0
            if last_err:
                failed.append(sym); log.warning("News fetch failed for %s: %s", sym, last_err)
            _time.sleep(pause)
    finally:
        if own:
            client.close()
        _save(cache)
    return {"ok": ok, "failed": failed, "skipped": skipped}


def watch_symbols(db: Session, scan: list[dict] | None = None) -> list[str]:
    """Which stocks deserve a news check: ones that pass or nearly pass the rules, and every open trade."""
    from app.db.models import JournalTrade, PaperTrade
    syms = [r["symbol"] for r in (scan or []) if r.get("verdict") in ("Pass", "Watch") and r.get("exchange") != "US"]
    syms += [t.symbol for t in db.scalars(select(JournalTrade).where(JournalTrade.exit_price.is_(None))).all()]
    syms += [t.symbol for t in db.scalars(select(PaperTrade).where(PaperTrade.status.in_(("pending", "open")))).all()]
    return list(dict.fromkeys(syms))[:40]
