import numpy as np
import pandas as pd
from app.services.setups import detect_setup


def frame(closes, vols=None, hi_pad=1.004):
    c = np.array(closes, dtype=float)
    return pd.DataFrame({"date": pd.date_range("2026-01-01", periods=len(c)).date, "open": c, "high": c * hi_pad, "low": c * 0.996, "close": c,
                         "volume": vols if vols is not None else np.full(len(c), 1000)})


UP = list(np.linspace(80, 120, 90))
HAMMER = [{"name": "Hammer", "bias": "bullish", "date": "2026-04-01", "strength": 60, "note": "x", "volume_ratio": 1.2}]


def test_only_pass_stocks_can_have_a_setup():
    assert detect_setup(frame(UP + [112, 113]), "Watch", HAMMER) is None
    assert detect_setup(frame(UP + [112, 113]), "Fail", HAMMER) is None


def test_pullback_needs_a_dip_near_the_20_day_average_and_a_bullish_candle():
    dip = UP + [124, 122, 120, 118, 117, 116.5, 116.5, 117, 117, 117.5]   # dipped from the recent high, near the 20-day average
    s = detect_setup(frame(dip), "Pass", HAMMER)
    assert s and s["type"] == "Pullback" and "Hammer" in s["label"]
    assert detect_setup(frame(dip), "Pass", []) is None                   # no candle, no setup
    assert detect_setup(frame(UP + [121, 122, 123]), "Pass", HAMMER) is None   # no dip, so not a pullback


def test_breakout_needs_a_new_20_day_high_on_volume():
    vols = np.full(94, 1000); vols[-1] = 2500
    base = UP + [100, 101, 102, 103]
    flat = base[:-1] + [125]                                          # closes above every recent high
    s = detect_setup(frame(flat, vols=vols, hi_pad=1.0), "Pass", [])
    assert s and s["type"] == "Breakout"
    assert detect_setup(frame(flat, vols=np.full(94, 1000), hi_pad=1.0), "Pass", []) is None   # same move on ordinary volume
