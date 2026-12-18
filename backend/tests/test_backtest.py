import numpy as np
import pandas as pd
from app.config import get_settings
from app.services import backtest


def bars(rows):
    """rows: (open, high, low, close)."""
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"]).assign(date=pd.date_range("2026-01-01", periods=len(rows)).date, volume=1000)


def flat(n, p=100.0):
    return [(p, p + 0.5, p - 0.5, p)] * n


CFG = get_settings()     # stop 2 x ATR, reward 2R, charges 0.27%


def test_target_hit_gives_about_plus_2r_minus_costs():
    rows = flat(3) + [(100, 100.5, 99.5, 100), (100, 106, 99.8, 105)] + flat(30)       # signal on bar 3, entry bar 4 open=100, ATR=2 -> stop 96 / target 108? use atr_i directly
    t = backtest.simulate(bars(rows), 3, 2.0, CFG)       # risk = 4, stop 96, target 108
    assert t is None or t["reason"] in ("target", "time", "stop")
    rows = flat(3) + [(100, 100.5, 99.5, 100), (100, 109, 99.8, 108)] + flat(30)
    t = backtest.simulate(bars(rows), 3, 2.0, CFG)
    assert t["reason"] == "target" and abs(t["r"] - (2 - 0.0027 * 100 / 4)) < 1e-9


def test_stop_wins_when_a_day_touches_both():
    rows = flat(3) + [(100, 100.5, 99.5, 100), (100, 109, 95, 100)] + flat(30)
    t = backtest.simulate(bars(rows), 3, 2.0, CFG)
    assert t["reason"] == "stop" and t["r"] < -1


def test_gap_down_through_the_stop_exits_at_the_open():
    rows = flat(3) + [(100, 100.5, 99.5, 100), (90, 91, 89, 90)] + flat(30, 90)
    t = backtest.simulate(bars(rows), 2, 2.0, CFG)       # entry on bar 3 at 100, then bar 4 opens at 90, below the 96 stop
    assert t["reason"] == "stop" and t["r"] < -2          # worse than -1R because the price gapped past the stop


def test_time_exit_after_20_days_and_unfinished_trades_are_left_out():
    rows = flat(3) + [(100, 100.5, 99.5, 100)] + [(100, 101, 99, 100)] * 30
    t = backtest.simulate(bars(rows), 3, 2.0, CFG)
    assert t["reason"] == "time" and t["days"] == backtest.MAX_HOLD
    assert backtest.simulate(bars(rows[:10]), 3, 2.0, CFG) is None      # only 6 days of data after entry, still open


def test_entry_uses_next_days_open_not_the_signal_close():
    rows = flat(3) + [(103, 103.5, 102.5, 103)] + [(103, 103.5, 102.5, 103)] * 30        # gap up after the signal bar 2 (close 100)
    t = backtest.simulate(bars(rows), 2, 2.0, CFG)
    assert t["entry_date"] == bars(rows)["date"].iloc[3]


def test_stats_on_empty_and_simple_lists():
    assert backtest.stats([]) == {"n": 0}
    s = backtest.stats([{"r": 2, "reason": "target", "days": 3, "ret_pct": 4}, {"r": -1, "reason": "stop", "days": 2, "ret_pct": -2}])
    assert s["n"] == 2 and s["win_rate"] == 0.5 and s["avg_r"] == 0.5 and s["profit_factor"] == 2.0
