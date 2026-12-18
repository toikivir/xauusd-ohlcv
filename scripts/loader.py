"""Loader helpers for the XAUUSD OHLCV archive.

    from scripts.loader import load, coverage, sanity
    df = load("td", "1h", start="2025-01-01", end="2026-01-01")

Only depends on pandas + pyarrow.
"""
from __future__ import annotations

import pathlib
import pandas as pd

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
FEEDS = ("td", "sift", "gc")
TFS = ("5m", "15m", "30m", "1h")


def path(feed: str, tf: str) -> pathlib.Path:
    if feed not in FEEDS:
        raise ValueError(f"feed must be one of {FEEDS}, got {feed!r}")
    if tf not in TFS:
        raise ValueError(f"tf must be one of {TFS}, got {tf!r}")
    p = DATA / f"{feed}_{tf}.parquet"
    if not p.exists():
        raise FileNotFoundError(p)
    return p


def load(
    feed: str = "td",
    tf: str = "1h",
    start: str | None = None,
    end: str | None = None,
    tz: str | None = None,
    index: bool = False,
    drop_weekends: bool = False,
) -> pd.DataFrame:
    """Load one feed/timeframe.

    start / end     inclusive/exclusive ISO date strings, compared in UTC.
                    start is inclusive, end is exclusive (so end="2026-01-01" keeps all of 2025).
    tz              convert the ``ts`` column to this timezone (e.g. "America/New_York").
    index           return a DataFrame indexed by ``ts`` instead of a RangeIndex.
    drop_weekends   drop Sat/Sun bars. Recommended for spot feeds: the TwelveData 5m
                    series contains phantom weekend bars that gold never traded.
    """
    df = pd.read_parquet(path(feed, tf))
    if drop_weekends:
        df = df[df["ts"].dt.dayofweek < 5]
    if start is not None:
        df = df[df["ts"] >= pd.Timestamp(start, tz="UTC")]
    if end is not None:
        df = df[df["ts"] < pd.Timestamp(end, tz="UTC")]
    df = df.reset_index(drop=True)
    if tz is not None:
        df["ts"] = df["ts"].dt.tz_convert(tz)
    if index:
        df = df.set_index("ts")
    return df


def coverage() -> pd.DataFrame:
    """Per-file bar counts, date ranges and flags, read from docs/coverage.csv."""
    return pd.read_csv(DATA.parent / "docs" / "coverage.csv")


def sanity(df: pd.DataFrame) -> dict:
    """Basic integrity report for any OHLC frame returned by load()."""
    ts = df["ts"]
    bad_hi = int((df["high"] < df[["open", "close"]].max(axis=1) - 1e-9).sum())
    bad_lo = int((df["low"] > df[["open", "close"]].min(axis=1) + 1e-9).sum())
    return {
        "bars": len(df),
        "duplicate_ts": int(ts.duplicated().sum()),
        "nulls": int(df[["open", "high", "low", "close"]].isna().sum().sum()),
        "non_monotonic": int((ts.diff().dropna() <= pd.Timedelta(0)).sum()),
        "high_below_body": bad_hi,
        "low_above_body": bad_lo,
        # Saturday bars are impossible for gold and are a feed artefact;
        # Sunday bars are mostly the legitimate Sunday-evening reopen.
        "saturday_bars": int((ts.dt.dayofweek == 5).sum()),
        "sunday_bars": int((ts.dt.dayofweek == 6).sum()),
        "start": str(ts.min()),
        "end": str(ts.max()),
    }


if __name__ == "__main__":
    print(coverage().to_string(index=False))
    print()
    print(sanity(load("td", "1h")))
