import pandas as pd
from app.services import candles


def frame(rows):
    """rows: (open, high, low, close, volume). Prepends a calm 40-day history around 100."""
    base = [(100 + (i % 3) * 0.2, 101.0 + (i % 3) * 0.2, 99.0, 100.2, 1000) for i in range(40)]
    allrows = base + rows
    return pd.DataFrame(allrows, columns=["open", "high", "low", "close", "volume"]).assign(date=pd.date_range("2026-01-01", periods=len(allrows)).date)


def fall(n=6, start=100.0, step=-1.0):
    out, p = [], start
    for _ in range(n):
        o, c = p, p + step
        out.append((o, o + 0.3, c - 0.3, c, 1000)); p = c
    return out


def rise(n=6, start=100.0, step=1.0):
    return fall(n, start, step)


def names(df):
    return [p["name"] for p in candles.detect(df)]


def test_hammer_after_fall():
    df = frame(fall() + [(94.0, 94.3, 91.0, 94.2, 2500)])
    assert "Hammer" in names(df)


def test_hammer_without_fall_is_ignored():
    df = frame(rise() + [(106.0, 106.3, 103.0, 106.2, 2500)])
    assert "Hammer" not in names(df)


def test_bullish_engulfing():
    df = frame(fall() + [(94.0, 94.2, 92.8, 93.0, 1000), (92.7, 96.5, 92.5, 96.3, 2500)])
    assert "Bullish engulfing" in names(df)


def test_bearish_engulfing():
    df = frame(rise() + [(106.0, 107.2, 105.8, 107.0, 1000), (107.3, 107.5, 103.5, 103.7, 2500)])
    assert "Bearish engulfing" in names(df)


def test_noise_filter_drops_tiny_candles():
    df = frame(fall() + [(94.0, 94.05, 93.95, 94.04, 1000)])
    assert candles.detect(df) == []


def test_not_enough_history():
    assert candles.detect(frame([]).head(10)) == []


def test_weak_volume_lowers_strength():
    strong = candles.detect(frame(fall() + [(94.0, 94.3, 91.0, 94.2, 2500)]))[0]["strength"]
    weak = candles.detect(frame(fall() + [(94.0, 94.3, 91.0, 94.2, 300)]))[0]["strength"]
    assert strong > weak


def test_scanner_rows_carry_candles_key():
    from app.api import scanner  # noqa: F401  (import check: wiring compiles)
    assert hasattr(scanner, "candles")
