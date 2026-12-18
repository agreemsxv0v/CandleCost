"""Headlines and the caution flag for one stock. A flag to read the story, never a prediction."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.config import get_settings
from app.db.models import Stock
from app.db.session import get_db
from app.services import news

router = APIRouter(prefix="/news", tags=["news"], dependencies=[Depends(current_user)])


def _out(symbol: str, error: str | None = None) -> dict:
    c = news.cached(symbol)
    items = c["items"] if c else []
    return {"symbol": symbol, "enabled": get_settings().news_enabled, "checked_at": c["fetched_at"] if c else None, "error": error,
            "summary": news.summarize(items) if c else None, "items": items}


def _stock(db: Session, symbol: str) -> Stock:
    s = db.scalar(select(Stock).where(Stock.symbol == symbol.upper()).limit(1))
    if s is None:
        raise HTTPException(404, "Unknown stock")
    return s


@router.get("/{symbol}")
def get_news(symbol: str, db: Session = Depends(get_db)):
    """Cached headlines. If they are older than the cache time, one fresh request is made now."""
    s = _stock(db, symbol)
    cfg = get_settings()
    err = None
    if cfg.news_enabled and not news.is_fresh(news.cached(s.symbol), cfg.news_cache_hours):
        r = news.refresh(db, [s.symbol], hours=cfg.news_cache_hours)
        err = "Could not reach the news source. Showing what was saved earlier." if r["failed"] else None
    return _out(s.symbol, err)


@router.post("/{symbol}/refresh")
def refresh_news(symbol: str, db: Session = Depends(get_db)):
    s = _stock(db, symbol)
    if not get_settings().news_enabled:
        raise HTTPException(400, "The news check is switched off (NEWS_ENABLED=false).")
    r = news.refresh(db, [s.symbol], force=True)
    return _out(s.symbol, "Could not reach the news source." if r["failed"] else None)
