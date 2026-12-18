"""Price sources sit behind one interface so a fallback (EODHD, Upstox) can be added without touching callers."""
import gzip
import json
import time
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Protocol
from urllib.parse import quote

import httpx
import pandas as pd


class SourceError(Exception):
    pass


@dataclass
class Meta:
    name: str = ""
    sector: str = ""
    currency: str = ""


class PriceSource(Protocol):
    name: str

    def fetch(self, yf_symbol: str, start: date | None) -> pd.DataFrame:
        """Return columns: date (datetime.date), open, high, low, close, volume."""

    def meta(self, yf_symbol: str) -> Meta: ...


class YFinanceSource:
    name = "yfinance"
    RETRY_WAITS = (1, 2, 4)  # growing waits, as in the proposal's auto-heal table

    def fetch(self, yf_symbol: str, start: date | None) -> pd.DataFrame:
        import yfinance as yf

        last: Exception | None = None
        for wait in (*self.RETRY_WAITS, None):
            try:
                kw = {"start": start.isoformat()} if start else {"period": "2y"}
                df = yf.Ticker(yf_symbol).history(interval="1d", auto_adjust=True, **kw)
                if df is None or df.empty:
                    raise SourceError(f"No data returned for {yf_symbol}")
                df = df.reset_index()
                df["date"] = pd.to_datetime(df["Date"]).dt.tz_localize(None).dt.date
                df = df.rename(columns={"Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"})
                return df[["date", "open", "high", "low", "close", "volume"]]
            except Exception as e:  # network, rate limit, bad ticker
                last = e
                if wait is not None:
                    time.sleep(wait)
        raise SourceError(f"{self.name} failed for {yf_symbol}: {last}")

    def meta(self, yf_symbol: str) -> Meta:
        import yfinance as yf

        try:
            info = yf.Ticker(yf_symbol).info or {}
        except Exception:
            return Meta()
        return Meta(name=info.get("longName") or info.get("shortName") or "", sector=info.get("sector") or "", currency=info.get("currency") or "")


INSTRUMENTS_URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"
HISTORY_URL = "https://api.upstox.com/v3/historical-candle/{key}/days/1/{to}/{frm}"


class UpstoxSource:
    """NSE end-of-day candles from Upstox (read-only Analytics Token). Prices are as traded, adjusted for splits, bonuses and demergers but not for dividends (checked against NSE closes)."""

    name = "upstox"

    def __init__(self, token: str, cache_dir: Path = Path("data"), client: httpx.Client | None = None):
        self.token = token
        self.cache = cache_dir / "upstox_NSE.json.gz"
        self.http = client or httpx.Client(timeout=30)
        self._map: dict[str, dict] | None = None

    def _instruments(self) -> dict[str, dict]:
        if self._map is None:
            fresh = self.cache.exists() and time.time() - self.cache.stat().st_mtime < 86400
            if not fresh:
                try:
                    r = self.http.get(INSTRUMENTS_URL, follow_redirects=True)
                    r.raise_for_status()
                    self.cache.parent.mkdir(parents=True, exist_ok=True)
                    self.cache.write_bytes(r.content)
                except Exception as e:
                    if not self.cache.exists():
                        raise SourceError(f"Could not download Upstox instrument list: {e}")
            rows = json.loads(gzip.decompress(self.cache.read_bytes()))
            self._map = {
                r["trading_symbol"].upper(): r
                for r in rows
                if r.get("segment") == "NSE_EQ" and r.get("instrument_type") == "EQ" and r.get("trading_symbol")
            }
        return self._map

    def _lookup(self, yf_symbol: str) -> dict:
        sym = yf_symbol.removesuffix(".NS").upper()
        row = self._instruments().get(sym)
        if not row:
            raise SourceError(f"{sym} not found in Upstox NSE equity list")
        return row

    def fetch(self, yf_symbol: str, start: date | None) -> pd.DataFrame:
        if not yf_symbol.endswith(".NS"):
            raise SourceError("Upstox source handles NSE symbols only")
        return self.fetch_key(self._lookup(yf_symbol)["instrument_key"], yf_symbol, start)

    def fetch_key(self, key: str, label: str, start: date | None) -> pd.DataFrame:
        """Daily candles for any Upstox instrument key (a stock or an index)."""
        yf_symbol = label
        today = date.today()
        frm = start or today - timedelta(days=5 * 365)
        url = HISTORY_URL.format(key=quote(key, safe=""), to=today.isoformat(), frm=frm.isoformat())
        last: Exception | None = None
        for wait in (*YFinanceSource.RETRY_WAITS, None):
            try:
                r = self.http.get(url, headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json"})
                if r.status_code in (401, 403):
                    raise SourceError("Upstox rejected the token (expired or wrong)")
                r.raise_for_status()
                candles = r.json().get("data", {}).get("candles", [])
                if not candles:
                    raise SourceError(f"No data returned for {yf_symbol}")
                df = pd.DataFrame([c[:6] for c in candles], columns=["ts", "open", "high", "low", "close", "volume"])
                df["date"] = pd.to_datetime(df["ts"].str[:10]).dt.date
                return df.sort_values("date")[["date", "open", "high", "low", "close", "volume"]].reset_index(drop=True)
            except SourceError:
                raise
            except Exception as e:
                last = e
                if wait is not None:
                    time.sleep(wait)
        raise SourceError(f"{self.name} failed for {yf_symbol}: {last}")

    def meta(self, yf_symbol: str) -> Meta:
        try:
            row = self._lookup(yf_symbol)
        except SourceError:
            return Meta()
        return Meta(name=row.get("name") or "", currency="INR")


class FallbackSource:
    """Try the primary source; on failure use the backup. `name` records which one answered last."""

    def __init__(self, primary: PriceSource, backup: PriceSource):
        self.primary, self.backup = primary, backup
        self.name = primary.name

    def fetch(self, yf_symbol: str, start: date | None) -> pd.DataFrame:
        try:
            df = self.primary.fetch(yf_symbol, start)
            self.name = self.primary.name
            return df
        except SourceError:
            df = self.backup.fetch(yf_symbol, start)
            self.name = self.backup.name
            return df

    def meta(self, yf_symbol: str) -> Meta:
        m = self.primary.meta(yf_symbol)
        if m.name and m.sector:
            return m
        b = self.backup.meta(yf_symbol)
        return Meta(name=m.name or b.name, sector=m.sector or b.sector, currency=m.currency or b.currency)


def get_source() -> PriceSource:
    from app.config import get_settings

    token = get_settings().upstox_analytics_token
    return FallbackSource(UpstoxSource(token), YFinanceSource()) if token else YFinanceSource()
