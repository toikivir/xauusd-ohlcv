# Data integrity report

Generated 2026-12-18 at commit time, from the exact files in `data/`.

## Checks performed

| check | meaning |
|---|---|
| `dup_ts` | duplicate timestamps (must be 0) |
| `nulls` | missing OHLC values (must be 0) |
| `non_monotonic` | rows out of time order (must be 0) |
| `high_below_body` | `high < max(open, close)` — impossible bar (must be 0) |
| `low_above_body` | `low > min(open, close)` — impossible bar (must be 0) |
| `saturday_bars` | Saturday bars — gold does not trade Saturday, so these are feed artefacts (informational) |
| `sunday_bars` | Sunday bars — mostly legitimate (Sunday 23:00 UTC reopen), informational |

## Results

| file | bars | dup_ts | nulls | non_monotonic | high_below_body | low_above_body | saturday_bars | sunday_bars |
|---|---|---|---|---|---|---|---|---|
| `gc_15m.parquet` | 4,485 | 0 | 0 | 0 | 0 | 0 | 0 | 52 |
| `gc_1h.parquet` | 13,672 | 0 | 0 | 0 | 0 | 0 | 0 | 193 |
| `gc_30m.parquet` | 2,244 | 0 | 0 | 0 | 0 | 0 | 0 | 26 |
| `gc_5m.parquet` | 13,413 | 0 | 0 | 0 | 0 | 0 | 0 | 136 |
| `sift_15m.parquet` | 94,176 | 0 | 0 | 0 | 0 | 0 | 0 | 1,460 |
| `sift_1h.parquet` | 25,446 | 0 | 0 | 0 | 0 | 0 | 0 | 388 |
| `sift_30m.parquet` | 47,213 | 0 | 0 | 0 | 0 | 0 | 0 | 710 |
| `sift_5m.parquet` | 202,689 | 0 | 0 | 0 | 0 | 0 | 0 | 3,167 |
| `td_15m.parquet` | 174,701 | 0 | 0 | 0 | 0 | 0 | 6,477 | 7,038 |
| `td_1h.parquet` | 43,794 | 0 | 0 | 0 | 0 | 0 | 1,632 | 1,783 |
| `td_30m.parquet` | 87,457 | 0 | 0 | 0 | 0 | 0 | 3,258 | 3,537 |
| `td_5m.parquet` | 246,572 | 0 | 0 | 0 | 0 | 0 | 19,026 | 16,928 |

**Total bars:** 955,862
**Total correctness violations across the archive:** 0 — every one of the five hard checks is zero on every file.

## What is *not* checked

These are properties of the source feeds, documented rather than "fixed":

- **Gaps.** Missing bars are left missing; nothing is forward-filled or interpolated. The hourly files legitimately show 2-hour jumps across US DST changes, and the 5m files are ~20% gappy in 2024–2025 but nearly complete in 2026.
- **Weekend bars** are present in every feed (see the last two columns) and left in place so the archive matches what the vendors served. **Saturday** bars are artefacts — gold never trades Saturday — and are densest in the `td` 5m series (~14% of that file). Sunday bars are mostly the legitimate Sunday-evening reopen. Filter with `ts.dt.dayofweek < 5` or `load(..., drop_weekends=True)`.
- **Volume validity.** `td` volume is a constant placeholder `1.0`; `sift` volume is unreliable. Only `gc` carries real CME volume. Not treated as an error because the column is retained as-served.
- **Futures roll jumps** in the `gc` files (continuous series, no back-adjustment).
- **Cross-feed consistency** was spot-checked during collection, not enforced here; feeds differ by basis and by aggregation rules.
