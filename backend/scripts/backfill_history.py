"""Replace each NSE stock's stored history with several years from Upstox (one consistent, split-adjusted source).

Run from the backend folder:  .venv/Scripts/python.exe scripts/backfill_history.py [years]
A stock is replaced only if its fetch succeeds, so a failure keeps the old data. A backup is taken first.
"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db.models import PriceDaily, Stock  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.services.backup import make_backup  # noqa: E402
from app.services.prices import upsert_candles  # noqa: E402
from app.services.sources import SourceError, UpstoxSource  # noqa: E402
from app.services.validation import clean_candles  # noqa: E402


def main(years: int = 8) -> None:
    token = get_settings().upstox_analytics_token
    if not token:
        sys.exit("UPSTOX_ANALYTICS_TOKEN is not set in backend/.env")
    print("backup:", make_backup())
    src = UpstoxSource(token)
    start = date.today() - timedelta(days=365 * years)
    ok, failed = 0, []
    with SessionLocal() as db:
        for s in db.scalars(select(Stock).where(Stock.exchange.in_(["NSE", "BSE"])).order_by(Stock.symbol)).all():
            try:
                raw = src.fetch(s.yf_symbol, start)
                df, issues = clean_candles(raw)
                if len(df) < 100:
                    raise SourceError(f"only {len(df)} usable rows")
            except SourceError as e:
                failed.append((s.symbol, str(e)[:70])); continue
            before = db.query(PriceDaily).filter(PriceDaily.stock_id == s.id).count()
            db.execute(delete(PriceDaily).where(PriceDaily.stock_id == s.id))
            ins, _ = upsert_candles(db, s, df, src.name)
            ok += 1
            print(f"{s.symbol:12} {before:5d} -> {ins:5d} rows  {df['date'].min()} .. {df['date'].max()}" + (f"  flags: {issues}" if issues else ""))
    print(f"done: {ok} replaced, {len(failed)} kept as before {failed}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8)
