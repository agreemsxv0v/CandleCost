import gzip
import json

import httpx
import pytest

from app.services.sources import FallbackSource, SourceError, UpstoxSource

ROWS = [
    {"segment": "NSE_EQ", "instrument_type": "EQ", "trading_symbol": "RELIANCE", "instrument_key": "NSE_EQ|INE002A01018", "name": "RELIANCE INDUSTRIES LTD"},
    {"segment": "NSE_FO", "instrument_type": "FUT", "trading_symbol": "RELIANCE FUT", "instrument_key": "NSE_FO|1"},
]
CANDLES = {"status": "success", "data": {"candles": [
    ["2026-12-16T00:00:00+05:30", 102, 105, 101, 104, 5000, 0],
    ["2026-12-15T00:00:00+05:30", 100, 103, 99, 102, 4000, 0],
]}}


def make(tmp_path, status=200, body=CANDLES):
    seen = []

    def handler(req: httpx.Request):
        seen.append(req)
        if req.url.host == "assets.upstox.com":
            return httpx.Response(200, content=gzip.compress(json.dumps(ROWS).encode()))
        return httpx.Response(status, json=body)

    return UpstoxSource("tok", tmp_path, httpx.Client(transport=httpx.MockTransport(handler))), seen


def test_fetch_sorted_and_encoded(tmp_path):
    src, seen = make(tmp_path)
    df = src.fetch("RELIANCE.NS", None)
    assert list(df["close"]) == [102, 104]  # oldest first
    call = seen[-1]
    assert "NSE_EQ%7CINE002A01018" in str(call.url)
    assert call.headers["Authorization"] == "Bearer tok"


def test_unknown_symbol_and_non_nse(tmp_path):
    src, _ = make(tmp_path)
    with pytest.raises(SourceError):
        src.fetch("NOPE.NS", None)
    with pytest.raises(SourceError):
        src.fetch("AAPL", None)


def test_bad_token(tmp_path):
    src, _ = make(tmp_path, status=401, body={})
    with pytest.raises(SourceError, match="token"):
        src.fetch("RELIANCE.NS", None)


def test_meta_name(tmp_path):
    src, _ = make(tmp_path)
    assert src.meta("RELIANCE.NS").name == "RELIANCE INDUSTRIES LTD"


def test_fallback_used_when_primary_fails(tmp_path):
    from tests.conftest import FakeSource

    src, _ = make(tmp_path)
    fb = FallbackSource(src, FakeSource(n=5))
    assert len(fb.fetch("AAPL", None)) == 5 and fb.name == "fake"
    fb.fetch("RELIANCE.NS", None)
    assert fb.name == "upstox"
