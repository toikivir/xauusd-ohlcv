# XAUUSD OHLCV — multi-feed, multi-timeframe candle archive

Historical gold price bars for backtesting, across **three independent price feeds** and **four timeframes**, all timestamps in UTC.

**955,862 bars total · 12 parquet files · 31 MB · 2020-01-01 → 2026-12-17**

```
data/
  td_5m.parquet    td_15m.parquet    td_30m.parquet    td_1h.parquet     ← primary feed (TwelveData XAU/USD spot)
  sift_5m.parquet  sift_15m.parquet  sift_30m.parquet  sift_1h.parquet   ← independent spot feed (Sifting.io)
  gc_5m.parquet    gc_15m.parquet    gc_30m.parquet    gc_1h.parquet     ← COMEX gold futures (GC=F)
docs/
  coverage.csv        per-file bar counts, date ranges, day counts, volume usability
  bars_per_year.json  bars per calendar year per file (spotting sparse years fast)
  qa_report.md        integrity checks and the exact results
scripts/
  loader.py           load any feed/timeframe with one call; sanity-checked
  refetch_example.py  how to extend the archive — API key from env var, never committed
CHECKSUMS.sha256      sha256 of every data file, for verifying a clone
```

---

## 1. Schema

Every file has the identical six-column schema and no index:

| column | dtype | meaning |
|---|---|---|
| `ts` | `datetime64[ns, UTC]` | **bar open time**, timezone-aware UTC |
| `open` | float64 | USD |
| `high` | float64 | USD |
| `low` | float64 | USD |
| `close` | float64 | USD |
| `volume` | float64 | see §4 — only meaningful for the `gc` files |

Rows are sorted ascending by `ts` with no duplicates (verified, see `docs/qa_report.md`).

```python
import pandas as pd
df = pd.read_parquet("data/td_1h.parquet")
df = df.set_index("ts")            # if you want a DatetimeIndex
```

Or use the bundled loader:

```python
from scripts.loader import load, coverage

df = load("td", "1h")                                  # everything
df = load("td", "1h", start="2025-01-01", end="2026-01-01")
df = load("sift", "15m", tz="Asia/Kolkata")             # convert timestamps
print(coverage())                                       # the table from §2
```

---

## 2. Coverage

| File | Bars | First bar (UTC) | Last bar (UTC) | Days traded | Years | Bars/day |
|---|---|---|---|---|---|---|
| `td_5m` | 246,572 | 2024-01-01 23:00 | 2026-11-30 23:55 | 993 | 2.9 | 248.3 |
| `td_15m` | 174,701 | 2020-01-24 02:00 | 2026-11-30 23:45 | 2,211 | 6.9 | 79.0 |
| `td_30m` | 87,457 | 2020-01-24 02:00 | 2026-11-30 23:30 | 2,211 | 6.9 | 39.6 |
| `td_1h` | 43,794 | 2020-01-24 02:00 | 2026-11-30 23:00 | 2,211 | 6.9 | 19.8 |
| `sift_5m` | 202,689 | 2020-01-01 23:00 | 2026-12-17 11:55 | 895 | 7.0 | 226.5 |
| `sift_15m` | 94,176 | 2020-08-02 22:00 | 2026-12-17 11:45 | 1,233 | 6.4 | 76.4 |
| `sift_30m` | 47,213 | 2020-06-01 00:00 | 2026-12-17 11:30 | 1,234 | 6.5 | 38.3 |
| `sift_1h` | 25,446 | 2020-08-02 22:00 | 2026-12-17 11:00 | 1,334 | 6.4 | 19.1 |
| `gc_5m` | 13,413 | 2026-10-08 04:00 | 2026-12-17 11:55 | 61 | 0.2 | 219.9 |
| `gc_15m` | 4,485 | 2026-10-08 04:00 | 2026-12-17 11:45 | 61 | 0.2 | 73.5 |
| `gc_30m` | 2,244 | 2026-10-08 04:00 | 2026-12-17 11:30 | 61 | 0.2 | 36.8 |
| `gc_1h` | 13,672 | 2024-07-28 22:00 | 2026-12-17 11:00 | 730 | 2.4 | 18.7 |

A "full" 24/5 gold day is 288 five-minute bars, 96 fifteen-minute, 48 thirty-minute, 24 hourly. Deviations from that are meaningful — see §4.

**Price range across the archive:** 1,451.43 → 5,626.80 USD. (`td` spot and `gc` futures differ by the futures basis — do not mix them inside one series.)

---

## 3. Why three feeds

Each feed fails differently, so agreement between them is the cheapest robustness check available.

- **`td` — TwelveData `XAU/USD` spot.** The primary archive: densest calendar coverage and the only feed with 6.9 years on 15m/30m/1h. Weakness: **5m only goes back to 2024-01** (vendor limit), and `volume` is not real.
- **`sift` — Sifting.io spot.** Independent vendor, different aggregation. Useful for "does this result survive on different data?" Weakness: sparse and ragged — 895 distinct days for 5m across a 7-year span, i.e. roughly half the calendar is missing, and the gaps are not at regular intervals.
- **`gc` — COMEX `GC=F` futures.** Real CME volume, and a genuinely different instrument (basis, contract rolls). Only a 2.4-year 1h sample and 61 days on 5m/15m/30m. Treat as a spot-check, not a backtest archive.

---

## 4. Known data quirks (read before trusting results)

1. **`td` volume is a placeholder.** Every row is `volume = 1.0` in all four `td` files — the field carries no information. Do not build volume filters, VWAP-by-volume, or liquidity screens on `td`. Use `gc` if you need real volume (CME contract counts).
2. **`sift` volume is unreliable** — medians of 0.2–1.7 with maxima in the hundreds of millions. Looks like a mixed or mis-scaled field. Ignore it.
3. **The `td` feed contains Saturday bars; the other two do not.** Gold does not trade Saturday, yet `td_5m` has 19,026 Saturday rows (7.7% of the file) and `td_15m` 6,477. `sift` and `gc` have **zero** Saturday bars — this is the one structural difference between the feeds, and a strong hint that TwelveData is padding or mis-stamping dead sessions. Sunday bars are different: all feeds have a small number (1–2%), which is the legitimate Sunday-evening reopen around 23:00 UTC. Filter `ts.dt.dayofweek < 5` — or `load(..., drop_weekends=True)` — before any day-boundary, Monday-open or session logic. Exact counts per file are in `docs/qa_report.md`.
4. **`td_5m` density is uneven across years:** 227 bars/day (2024), 230 (2025), 287 (2026). Ideal is 288, so 2024–2025 are ~20% gappy while 2026 is nearly complete. Any 5m backtest comparing 2025 to 2026 is comparing datasets of different quality — worth a gap audit before drawing conclusions.
5. **Timezone.** Everything is UTC bar-open. If you want New York sessions, convert to `America/New_York` and remember US DST shifts the UTC session boundaries twice a year (this also explains the 2-hour gaps visible in the hourly files each spring/autumn).
6. **No DST/roll adjustment is applied**, and the `gc` files are a continuous futures series — there are contract-roll jumps in them.
7. **Bars are not gap-filled.** If a bar is missing, it is absent — there are no synthetic rows. `loader.py` will not interpolate for you.

---

## 5. Rebuilding / extending the archive

`scripts/refetch_example.py` shows the pattern: read the API key from an environment variable, fetch in bounded pages, append, de-duplicate on `ts`, re-sort.

```bash
export TWELVEDATA_API_KEY="..."      # never commit this
python scripts/refetch_example.py --tf 5m --start 2026-12-01
```

Practical notes learned the hard way while building this archive:
- Fetch **14-day chunks** with roughly 20 s between requests; larger windows get rejected and **rejected chunks still consume API credits**.
- Never run two fetchers against the same key concurrently.
- TwelveData's 5m endpoint does not serve history before 2024 on this plan, no matter how you paginate.

---

## 6. Verifying a clone

```bash
sha256sum -c CHECKSUMS.sha256
```

Every file should report `OK`. `docs/qa_report.md` records the integrity checks run at commit time.

---

## 7. Provenance and terms

Bars were downloaded from TwelveData (`XAU/USD`), Sifting.io (spot gold) and Yahoo Finance (`GC=F`) over the period Jan 2024 – Dec 2026 and stored as-is with no cleaning beyond de-duplication and sorting.

The underlying market data belongs to those vendors and/or their upstream exchanges. Their terms of service restrict **redistribution** of raw data. This repository is private for that reason — keep it private, and check your vendor agreements before making any of it public or sharing it outside accounts you control.

No API keys, credentials or vendor tokens are stored anywhere in this repository.
