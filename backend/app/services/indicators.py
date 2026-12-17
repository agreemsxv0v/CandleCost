import numpy as np
import pandas as pd


def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = up / dn.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def macd(close: pd.Series) -> tuple[pd.Series, pd.Series]:
    line = close.ewm(span=12, adjust=False).mean() - close.ewm(span=26, adjust=False).mean()
    return line, line.ewm(span=9, adjust=False).mean()


def compute(df: pd.DataFrame) -> pd.DataFrame:
    """df has date, open, high, low, close, volume (oldest first). Only past data is used for each row (no look-ahead)."""
    out = df.copy()
    c = out["close"]
    out["sma20"], out["sma50"], out["sma150"], out["sma200"] = (sma(c, n) for n in (20, 50, 150, 200))
    out["rsi14"] = rsi(c)
    out["atr14"] = atr(out)
    out["macd"], out["macd_signal"] = macd(c)
    out["vol_avg20"] = out["volume"].rolling(20).mean()
    return out
