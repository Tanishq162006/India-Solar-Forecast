# Blind test, 25 June 2025 to 2 November 2026: rules written before any score (26 December 2026)

**Why.** Scores for January-June 2025 were known while later parts of the study were designed. This period has never been used for any forecast, choice or score.

**What was already seen.** Monthly mean and peak output and data-quality counts for the new period, but no forecast or error. Peaks rose from about 65 GW in spring 2025 to about 94 GW in October 2026, so capacity growth is a known shift.

## Timing correction (found after the January-June 2025 scores)
The study assumed that a reading labelled h describes the hour centred on h. A comparison with 15-minute Grid-India readings (November 2024-June 2025, 2,948 daylight hours) shows that it is the mean from h:00 to h+1:00 IST: mean absolute difference 160 MW, against 4,267 MW for the centred hour. The time zone is confirmed as IST by the same match. The daily profile in January-June 2024 has the same centre as in the same months of 2025, so the correction is applied to all of 2024. Sunlight for label h becomes the average of the two GFS hours it straddles; cloud, temperature and solar position are taken at h:30; the satellite estimate is averaged the same way. A day's last label ends at midnight, so the 18-hour reporting rule still holds.

## Systems scored (all fitted on 2024 data only and hashed before scoring)
1. **Original**: the frozen models of the main study (`artifacts/freeze.json`), with their original centred weather inputs and calibration.
2. **Corrected**: the same model types, grids, splits and rules, retrained with corrected timing (`config/experiment_corrected.yaml`).
3. **Experiment winners**: the model experiment is repeated with corrected timing, same rules and grids, and its validation winner (November-December 2024) is chosen anew. The original winner is scored too, refitted deterministically to October 2024.
4. **Baselines**: persistence, 7-day median, scaled persistence. The reference is scaled persistence, chosen on 2024 data.
Secondary, labelled as such: the corrected winner refitted at the start of each month on all earlier data; and the simulated paths (adaptive process, parameters from July-December 2024).

## Data
- **Output.** 15-minute national solar readings compiled from Grid-India daily reports by a public repository; no licence is shown, so the file is not redistributed. SHA-256 7e40f6aa0ff7dd2149d18ddb98a68d4cb69d56dce0e8d434af628bc8289949af. Values are instantaneous. The hourly value for label h is the trapezoidal mean of the readings at h:00, h:15, h:30, h:45 and h+1:00, and exists only if all five are usable.
- **15-minute screening, fixed here.** Unusable: missing; more than 10,000 MW from the median of the five readings centred on it; above 1,000 MW between 20:00 and 04:59; or part of a run of three or more identical readings above 200 MW. The hourly rules of `config/experiment.yaml` then apply unchanged. Negative hourly values are not scored.
- **Lagged inputs** also come from this source, from 1 June 2025, under the same 18-hour rule. No model input uses a reading from after 23:59 on day D-1.
- **Weather.** The 00 UTC GFS run of day D, with the integrity and published-before-issue checks of the main study. A day failing any check is dropped for every model.
- **Missing days.** Rows are daylight hours (06:00-18:00 labels) with a usable reading on days with weather and with at least 4 of the 7 preceding usable days present. All models are scored on identical rows.

## Measures
- **Primary:** daylight MAE in MW and skill against scaled persistence, over the whole period.
- **Primary comparisons**, paired 7-day block bootstrap, 5,000 resamples, 95%: (a) weather against lag-only for ridge and for boosted trees, original and corrected; (b) each weather system and winner against scaled persistence; (c) corrected against original, for ridge, boosted trees and the winners. Blocks of 3 and 14 days as a check.
- **Secondary:** MAE as a share of mean output (output grows); results by quarter and for the monsoon months June-September; 80% interval coverage, width and pinball loss, raw and calibrated; path coverage.

Everything is scored once. Nothing is chosen, tuned or dropped after seeing the result, and all systems are reported. If a bug forces a rerun, the reason and both sets of results are recorded in `docs/decisions.md`.
