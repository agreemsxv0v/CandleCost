"""Market index history (Nifty 50 and friends) from Upstox, stored like stocks but kept out of the watchlist."""
from datetime import timedelta

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import PriceDaily, Stock
from app.services.prices import last_price_date, upsert_candles
from app.services.sources import SourceError, UpstoxSource
from app.services.validation import clean_candles

# (symbol shown in the app, name, Upstox instrument key)
INDICES = [
    ("NIFTY50", "Nifty 50", "NSE_INDEX|Nifty 50"),
    ("BANKNIFTY", "Nifty Bank", "NSE_INDEX|Nifty Bank"),
    ("NIFTYIT", "Nifty IT", "NSE_INDEX|Nifty IT"),
    ("NIFTYMID100", "Nifty Midcap 100", "NSE_INDEX|NIFTY MIDCAP 100"),
    ("NIFTY500", "Nifty 500", "NSE_INDEX|Nifty 500"),
    ("INDIAVIX", "India VIX", "NSE_INDEX|India VIX"),
]
YEARS = 8


def refresh_indices(db: Session, src: UpstoxSource) -> dict:
    """Backfill on first run, then only what is missing. One failing index never stops the others."""
    done, failed = 0, []
    for symbol, name, key in INDICES:
        st = db.scalar(select(Stock).where(Stock.symbol == symbol, Stock.exchange == "INDEX"))
        if not st:
            st = Stock(symbol=symbol, exchange="INDEX", yf_symbol=key, name=name, currency="INR", in_watchlist=False)
            db.add(st); db.flush()
        last = last_price_date(db, st.id)
        start = (last - timedelta(days=5)) if last else None       # None = the source's default 5 years; ask for more on first run
        if start is None:
            from datetime import date
            start = date.today() - timedelta(days=365 * YEARS)
        try:
            df, _ = clean_candles(src.fetch_key(key, symbol, start))
            upsert_candles(db, st, df, src.name)
            done += 1
        except SourceError as e:
            db.rollback(); failed.append((symbol, str(e)[:60]))
    return {"updated": done, "failed": failed}


def index_summary(db: Session) -> list[dict]:
    out = []
    for symbol, name, _ in INDICES:
        st = db.scalar(select(Stock).where(Stock.symbol == symbol, Stock.exchange == "INDEX"))
        if not st:
            continue
        rows = db.execute(select(PriceDaily.date, PriceDaily.close).where(PriceDaily.stock_id == st.id).order_by(PriceDaily.date.desc()).limit(260)).all()
        if len(rows) < 2:
            continue
        c = pd.Series([r.close for r in reversed(rows)])
        out.append({"symbol": symbol, "name": name, "value": round(float(c.iloc[-1]), 2), "change_pct": round(float(c.iloc[-1] / c.iloc[-2] - 1) * 100, 2),
                    "as_of": str(rows[0].date), "spark": [round(float(x), 2) for x in c.tail(30)],
                    "above50": bool(c.iloc[-1] > c.tail(50).mean()) if len(c) >= 50 else None,
                    "above200": bool(c.iloc[-1] > c.tail(200).mean()) if len(c) >= 200 else None,
                    "from_high_pct": round(float(1 - c.iloc[-1] / c.tail(252).max()) * 100, 1)})
    return out
