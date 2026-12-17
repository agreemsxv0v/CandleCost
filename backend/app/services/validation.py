"""Stage-2 style data checks. Bad rows are dropped and reported, never stored silently."""
import pandas as pd


def clean_candles(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    issues: list[str] = []
    n0 = len(df)
    df = df.dropna(subset=["open", "high", "low", "close"]).copy()
    if len(df) < n0:
        issues.append(f"dropped {n0 - len(df)} rows with missing prices")
    bad = (df["high"] < df["low"]) | (df[["open", "high", "low", "close"]] <= 0).any(axis=1)
    if bad.any():
        issues.append(f"dropped {int(bad.sum())} rows with impossible prices (high<low or price<=0)")
        df = df[~bad]
    df = df.drop_duplicates(subset="date", keep="last").sort_values("date")
    # unexplained jumps over 40% are flagged (could be an unadjusted split) but kept for review
    jump = df["close"].pct_change().abs() > 0.40
    if jump.any():
        issues.append(f"{int(jump.sum())} day(s) with a jump over 40%: check split/bonus adjustment")
    df["volume"] = df["volume"].fillna(0).astype("int64")
    return df, issues
