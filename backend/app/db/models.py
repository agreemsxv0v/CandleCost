from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Stock(Base):
    __tablename__ = "stocks"
    __table_args__ = (UniqueConstraint("symbol", "exchange"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)        # RELIANCE
    exchange: Mapped[str] = mapped_column(String(8))                    # NSE | BSE | US
    yf_symbol: Mapped[str] = mapped_column(String(40))                  # RELIANCE.NS
    name: Mapped[str] = mapped_column(String(160), default="")
    sector: Mapped[str] = mapped_column(String(80), default="")
    currency: Mapped[str] = mapped_column(String(8), default="INR")
    in_watchlist: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    prices: Mapped[list["PriceDaily"]] = relationship(back_populates="stock", cascade="all, delete-orphan")


class PriceDaily(Base):
    """One row per stock per trading day. Upserted, never silently edited."""
    __tablename__ = "prices_daily"
    __table_args__ = (UniqueConstraint("stock_id", "date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id", ondelete="CASCADE"), index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(24), default="yfinance")  # every candle records its source

    stock: Mapped[Stock] = relationship(back_populates="prices")


class JournalTrade(Base):
    """A trade you took (or paper-traded). Symbol is plain text so history survives removing the stock from the watchlist."""
    __tablename__ = "journal_trades"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    entry_date: Mapped[date] = mapped_column(Date)
    entry_price: Mapped[float] = mapped_column(Float)
    stop: Mapped[float] = mapped_column(Float)
    target: Mapped[float | None] = mapped_column(Float, nullable=True)
    shares: Mapped[int] = mapped_column(Integer)
    exit_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    exit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    emotion: Mapped[str] = mapped_column(String(16), default="Calm")
    followed_plan: Mapped[bool] = mapped_column(Boolean, default=True)
    mistakes: Mapped[str] = mapped_column(String(200), default="")  # comma separated
    note: Mapped[str] = mapped_column(Text, default="")  # stored encrypted
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class PaperTrade(Base):
    """A practice trade followed by the app: entered at the next day's open, then stop / target / 20-day limit, exactly like the back-test."""
    __tablename__ = "paper_trades"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    setup_type: Mapped[str] = mapped_column(String(16), default="Manual")      # Pullback | Breakout | Manual
    setup_label: Mapped[str] = mapped_column(String(80), default="")
    signal_date: Mapped[date] = mapped_column(Date)                              # the close the idea was seen on
    atr: Mapped[float] = mapped_column(Float)                                    # 14-day ATR at the signal
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)   # pending | open | closed
    entry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    entry_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    stop: Mapped[float | None] = mapped_column(Float, nullable=True)
    target: Mapped[float | None] = mapped_column(Float, nullable=True)
    shares: Mapped[int | None] = mapped_column(Integer, nullable=True)
    exit_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    exit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    exit_reason: Mapped[str | None] = mapped_column(String(12), nullable=True)   # stop | target | time | skipped
    days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    r_multiple: Mapped[float | None] = mapped_column(Float, nullable=True)
    pnl: Mapped[float | None] = mapped_column(Float, nullable=True)              # rupees, after charges
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class PipelineRun(Base):
    """One price-update run, scheduled or started by hand, so failures are visible later."""
    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    trigger: Mapped[str] = mapped_column(String(12))            # nightly | manual
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="running")  # running | ok | partial | failed
    updated: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[str] = mapped_column(String(600), default="")       # comma separated symbols
    source: Mapped[str] = mapped_column(String(24), default="")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    token_version: Mapped[int] = mapped_column(Integer, default=0)       # bump to sign out every device
    totp_secret: Mapped[str] = mapped_column(String(300), default="")    # encrypted
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    last_totp_step: Mapped[int] = mapped_column(Integer, default=0)      # blocks re-use of a code
    recovery_hashes: Mapped[str] = mapped_column(String(2000), default="")  # comma separated keyed hashes
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LoginEvent(Base):
    __tablename__ = "login_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    username: Mapped[str] = mapped_column(String(64), default="")
    ip: Mapped[str] = mapped_column(String(64), default="")
    ok: Mapped[bool] = mapped_column(Boolean, default=False)
    event: Mapped[str] = mapped_column(String(32), default="login")   # login | 2fa | recovery | password | lockout ...
    detail: Mapped[str] = mapped_column(String(120), default="")
