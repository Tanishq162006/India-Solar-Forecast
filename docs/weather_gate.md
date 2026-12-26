# Weather gate: archived operational GFS forecasts

Result: **all three gates passed and the full period was acquired. 540 of 540 target days are complete** (2024-01-02 to 2025-06-24). Acquired 2026-12-26. Machine-readable results: `data/weather/gate_results.json`.

## Source and design
- NOAA GFS 0.25°, operational 00 UTC run of day D, for local target day D+1. Public bucket `noaa-gfs-bdp-pds`, anonymous HTTPS byte ranges located through each file's `.idx`.
- 31 GRIB messages per run: DSWRF surface average at leads 23–39 (17), and instantaneous TCDC entire atmosphere and TMP 2 m at leads 23, 24, 27, 30, 33, 36, 39 (14).
- Label h IST is UTC lead 18.5+h, so the window [h−30 min, h+30 min] is exactly GFS bin [18+h, 19+h]. IST and the centred window are assumptions about the solar workbook, not verified facts.
- GFS averages restart every 6 h (18–23, 18–24, 24–25, …, 24–30, 30–31, …). Hourly means are `n·a_n − (n−1)·a_{n−1}`, only when both windows have the same start; a one-hour window is used directly. Any other nesting raises an error.
- TCDC and TMP are linearly interpolated to the label instant between bracketing leads of the same run. Beyond lead 24 those leads are 3 h apart, so sub-3-hour cloud changes are smoothed.
- No GRIB is stored. Site values, SHA-256, byte range, ETag and Last-Modified are kept per message (`provenance.parquet`).

Nearest cells used (lat, lon): Rajasthan 27.0, 71.0; Gujarat 23.0, 72.5; Tamil Nadu 11.0, 77.0; Karnataka 14.0, 77.25; Andhra Pradesh 15.5, 78.25; Madhya Pradesh 24.5, 81.5; Maharashtra 20.0, 75.25; Uttar Pradesh 25.5, 79.5. These are unweighted proxy points, not a national measurement.

## Checks on every message
Status 206, exact length and Content-Range; `GRIB`/`7777` markers and section-0 length; centre kwbc, operational status 0, forecast type, generating process 96; run date and time; step range equal to the `.idx`; parameter, surface, units and product template; 1440×721 grid from 90N 0E; no missing cells; site values within DSWRF 0–1400 W/m², cloud 0–100 %, temperature −30–60 °C; one ETag for all messages of a file. A same-length change inside the packed data would be caught only by TLS or a decode failure, because GRIB2 has no checksum.

Skip rule: a run lacking any field is `complete=False` with a reason. Nothing is substituted. It was never triggered.

## Results
| Gate | Outcome |
|---|---|
| 1. Packaged field, run 2024-07-01 f025 | Passed. Live range 467977572–468785694 (808,123 bytes) and packaged file both have SHA-256 `884f1b8b…cde9`; both decode to 10.18, 0.42, 0.66 W/m² |
| 2. Full day, target 2024-07-02 | Passed. 31/31 fields, 24,312,140 bytes, 3.9 s |
| 3. Ten development dates in 2024 | Passed. 10/10 days, 310/310 fields, 248,027,468 bytes, 28.9 s |
| Full period | 540/540 days, 16,740/16,740 fields; the 529 runs not already cached took 1,122.9 s |

Gate 3 targets, fixed in the script beforehand: 2024-01-02, 02-10, 03-15, 04-20, 05-25, 06-15, 08-10, 09-20, 10-15, 12-25.

**Transfer:** 13,403,302,582 bytes of GRIB messages plus 378,759,484 bytes of `.idx` files, 13.78 GB in total.

**Failures:** two dropped connections (run 2024-04-18 f031 `.idx`; run 2024-08-27 f039 temperature). Both succeeded on retry. No final failures.

**Availability:** the latest S3 Last-Modified among a run's files is no later than the 12:30 UTC (18:00 IST) issue time for **540 of 540 runs (100 %)**. It falls 3.67 h (minimum), 3.76 h (median) and 4.23 h (maximum) after the 00 UTC run time, so at least 8.2 h before issue. This shows that the stored object existed by then. It does not separately prove that a user could have downloaded it at that moment.

## Physical checks, full period
| Check | Result |
|---|---|
| Derived hourly radiation bins (8 sites) | 69,120, maximum 1,076.5 W/m² |
| Negative bins, clipped to 0 | 2,199, lowest −0.08 W/m² (packing precision amplified by subtraction) |
| Bins below −1 W/m² (would be flagged) | 0 |
| Bins with the sun down throughout | 12,079, highest 0.08 W/m² |
| Bins above top-of-atmosphere irradiance (where that exceeds 50 W/m²) | 0; highest ratio 0.83 |
| Unfetched bin [22, 23], used only as `dswrf_prev` at h=5 | 4,320 site-days, all dark by solar geometry, set to 0 |
| Temperature at labels | 8.3 to 49.0 °C |
| Cloud at labels | 0 to 100 % |
| `hourly.parquet` | 64,800 rows, no NaN, no duplicate keys |

Time-alignment test: moving the solar geometry against the radiation bins by one hour in either direction makes 5,997 or 6,679 bins exceed top-of-atmosphere irradiance. At the alignment used, none do. This confirms the GFS time axis, not the solar workbook's clock.

## Reproduce
```
PYTHONPATH=src .venv/bin/python scripts/fetch_weather.py gate     # then: sample, full, build
PYTHONPATH=src .venv/bin/python -m pytest tests/test_weather.py   # offline
```
Reruns fetch only what `data/weather/cache/` lacks. `build` needs no network.
