from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./data/candlecast.db"
    secret_key: str
    access_token_minutes: int = 720
    admin_username: str
    admin_password_hash: str
    # The frontend may run on localhost or on a LAN address (phone testing).
    cors_origin_regex: str = r"http://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+):\d+"
    # Read-only Upstox Analytics Token (backend .env only). Empty = use yfinance.
    upstox_analytics_token: str = ""
    # Nightly update, IST (NSE closes 15:30; Upstox/yfinance data settles shortly after).
    nightly_update_enabled: bool = True
    nightly_update_time: str = "16:30"
    # Risk rules (the proposal's defaults). Capital is in rupees; the risk card is shown for Indian stocks only.
    capital: float = 200000
    risk_per_trade_pct: float = 1.0
    max_position_pct: float = 20.0
    atr_stop_multiple: float = 2.0
    reward_risk: float = 2.0
    charges_pct: float = 0.27
    # Portfolio limits, checked against your Journal trades. Losses are shares of capital.
    max_daily_loss_pct: float = 2.0
    max_weekly_loss_pct: float = 4.0
    max_open_positions: int = 5
    max_total_exposure_pct: float = 60.0
    # Optional Telegram alerts (backend .env only). Leave empty to see alerts in the app only.
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    # Encryption key for secrets and private text (generate with: python -c "from app.crypto import new_key; print(new_key())").
    data_encryption_key: str = ""
    # Extra allowed browser origins for a hosted site, comma separated, e.g. https://app.example.com
    cors_origins: str = ""
    # News check (a caution flag from free headlines). Switch off to never contact the news source.
    news_enabled: bool = True
    news_cache_hours: int = 6
    # Long-term track: refresh Yahoo's free summary numbers (valuation, debt, growth) about once a week. False = never contact Yahoo for them.
    fundamentals_enabled: bool = True
    # Discover page: a daily market-wide news scan for stocks you do not watch yet. False = never contact the news source for it.
    discover_enabled: bool = True
    # Daily pipeline: how many times a failing step is tried, and the pause between tries (seconds).
    pipeline_retries: int = 3
    pipeline_retry_delay_s: int = 20
    backup_enabled: bool = True
    # Also copy each encrypted backup to this folder (e.g. a cloud-synced folder or USB drive), so a copy lives off this machine.
    backup_copy_dir: str = ""
    # Folder holding the built website (frontend/dist). When set, the API serves the app itself: one address, one port, no CORS.
    static_dir: str = ""
    backup_keep: int = 14
    app_name: str = "CandleCost"
    max_login_failures: int = 5
    login_lockout_seconds: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
