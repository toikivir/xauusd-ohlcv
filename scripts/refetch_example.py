"""Example: extend the archive with new bars, without ever hardcoding a key.

The key is read from the environment so it can never be committed:

    export TWELVEDATA_API_KEY="..."
    python scripts/refetch_example.py --tf 5m --start 2026-12-01 --end 2026-12-15

Notes that cost real API credits to learn:
  * fetch in <=14-day chunks and sleep ~20s between requests;
    oversized windows are rejected and rejections still burn credits.
  * never run two fetchers against the same key at the same time.
  * the 5m endpoint will not serve history before 2024 on a standard plan.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import pathlib
import sys
import time
import urllib.parse
import urllib.request

import pandas as pd

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
URL = "https://api.twelvedata.com/time_series"
KEY_ENV = "TWELVEDATA_API_KEY"
CHUNK_DAYS = 14
SLEEP_S = 20


def fetch_chunk(tf: str, start: dt.date, end: dt.date, key: str) -> list[dict]:
    params = {
        "symbol": "XAU/USD",
        "interval": tf,
        "start_date": f"{start} 00:00:00",
        "end_date": f"{end} 00:00:00",
        "outputsize": 5000,
        "timezone": "UTC",
        "apikey": key,
    }
    req = urllib.request.Request(f"{URL}?{urllib.parse.urlencode(params)}")
    with urllib.request.urlopen(req, timeout=60) as r:
        import json

        payload = json.load(r)
    if payload.get("status") == "error" or "values" not in payload:
        raise RuntimeError(f"API error: {payload.get('message', payload)}")
    out = []
    for v in payload["values"]:
        out.append(
            {
                "ts": pd.Timestamp(v["datetime"], tz="UTC"),
                "open": float(v["open"]),
                "high": float(v["high"]),
                "low": float(v["low"]),
                "close": float(v["close"]),
                "volume": float(v.get("volume") or 1.0),
            }
        )
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tf", default="5m", choices=["5m", "15m", "30m", "1h"])
    ap.add_argument("--start", required=True, help="YYYY-MM-DD (UTC)")
    ap.add_argument("--end", required=True, help="YYYY-MM-DD (UTC, exclusive)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    key = os.environ.get(KEY_ENV)
    if not key:
        print(f"set {KEY_ENV} first (never commit the key)", file=sys.stderr)
        return 2

    target = DATA / f"td_{a.tf}.parquet"
    old = pd.read_parquet(target) if target.exists() else pd.DataFrame(
        columns=["ts", "open", "high", "low", "close", "volume"]
    )

    start, end = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end)
    chunks, cur = [], start
    while cur < end:
        nxt = min(cur + dt.timedelta(days=CHUNK_DAYS), end)
        chunks.append((cur, nxt))
        cur = nxt
    print(f"{len(chunks)} chunk(s) of <= {CHUNK_DAYS} days -> {target}")

    new_rows: list[dict] = []
    for i, (s, e) in enumerate(chunks, 1):
        print(f"  [{i}/{len(chunks)}] {s} .. {e}", end="", flush=True)
        try:
            got = fetch_chunk(a.tf, s, e, key)
            new_rows.extend(got)
            print(f"  {len(got)} bars")
        except Exception as exc:  # keep going: gaps are normal at the edges
            print(f"  FAILED ({exc})")
        if i < len(chunks):
            time.sleep(SLEEP_S)

    if not new_rows or a.dry_run:
        print(f"dry run / nothing fetched: {len(new_rows)} new rows")
        return 0

    merged = (
        pd.concat([old, pd.DataFrame(new_rows)], ignore_index=True)
        .drop_duplicates(subset="ts", keep="last")
        .sort_values("ts")
        .reset_index(drop=True)
    )
    merged.to_parquet(target, index=False)
    print(f"wrote {target}: {len(old)} -> {len(merged)} bars, "
          f"{merged['ts'].min()} .. {merged['ts'].max()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
