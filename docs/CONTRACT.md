# Interface contract
Python: `.venv/bin/python` with `PYTHONPATH=src` (libraries are installed globally; the venv sees them). Package `isf`; config `config/experiment.yaml` via `isf.load_config()`. All timestamps in artifacts are naive IST labels unless the name ends in `_utc`. Power in MW. IST is an assumption, never call it verified.

## Weather -> data/weather/
- `gfs_points.parquet`: raw extracted values. run_date, lead, var (dswrf|tcdc|t2m), step_start, step_end, site, value (native units), last_modified_utc, sha256, bytes.
- `runs.parquet`: one row per target day. target_date, run_utc, issue_utc, complete, reason, max_last_modified_utc, availability_evidenced (max_last_modified_utc <= issue_utc).
- `hourly.parquet`: one row per (target_ts, site), hours 5..19, complete days only. dswrf_c (W/m2, hourly mean of the bin centred on the label), dswrf_prev, dswrf_next (adjacent bins), tcdc (%), t2m_c (degC), run_utc.

## Forecast artifacts -> artifacts/
- `test_predictions.parquet` and `.csv`: one row per hour of the test period.
  target_ts, target_date, hour, issue_ts, daylight, y_raw, negative, night_implausible, stuck, spike, eligible, has_weather, latest_obs_ts (newest observation used), weather_run_utc, weather_available_utc,
  point forecasts `p__{model}` for model in persistence, median7, scaled_persistence, ridge_lag, ridge_wx, hgb_lag, hgb_wx,
  calibrated quantiles `q__{hgb_lag|hgb_wx}__{10|20|33|50|90}`, uncalibrated `qraw__...`. `_wx` columns are NaN when has_weather is False and absent if the weather gate failed. hgb point = uncalibrated median.
- `summary.json`: baseline (chosen on development data), primary results, counts, freeze hash, weather gate status.
- `tables/point_metrics.csv`: rows_set (all|common), hours (daylight|all), model, n, n_days, mae, rmse, bias, ramp_mae, skill.
- `tables/metrics_by_hour.csv`, `tables/metrics_by_month.csv`: rows_set, model, hour|month, n, mae, bias.
- `tables/bootstrap.csv`: a, b, rows_set, block_days, mean_diff_mw (MAE a - MAE b; positive = b better), lo, hi, skill, skill_lo, skill_hi, reps, n_days.
- `tables/quantile_metrics.csv`: rows_set, model, calibrated, pinball_{10,20,33,50,90}, pinball_mean, coverage80, width80_mean, crossings_raw, n.
- `tables/reliability.csv`: model, calibrated, nominal, empirical, n. `tables/coverage_by.csv`: model, by (hour|month), key, coverage80, width80, n.
- `tables/scheduling.csv`: ratio, tau, schedule, rows_set, mean_loss, short_loss, excess_loss, reduction_vs_baseline, lo, hi, n.
- `tables/allocation.csv`: ratio, schedule, alpha_short, alpha_excess, developer, buyer_grid, total.
- `tables/sensitivity.csv`: check, model, n, mae, skill, note.
Functions for live recomputation: `isf.scheduling`.

Notes added after implementation: `hgb_wx8` is an exploratory extra point model. Predictions also hold `scale`, `implausible`, `availability_evidenced`, `u__{model}` (unclipped point) and `crossed__{model}`. Without weather only the `all` row set exists; `_wx` models appear only in `common`. `reliability.csv` and `coverage_by.csv` use the common daylight rows (all, without weather). In `scheduling.csv`, `reduction_vs_baseline`, `lo`, `hi` are fractions and schedule names are text. `summary.weather_gate` is "passed" or "not available". `audit.json` and `freeze.json` are described by `isf.pipeline`.

## Sunlight chain (added after the 2025 scores were seen; descriptive, changes no model) -> artifacts/tables/
Story: tomorrow's sunlight is forecast (NOAA GFS) -> sunlight is converted to expected generation (the models) -> the country plans. "Sunlight" = surface downward shortwave radiation, W/m2, unweighted mean of the 3 primary sites. "Satellite" = NASA POWER hourly (CERES-based) estimate at the same points: a check, never a model input, itself an estimate and not ground truth.
- `sunlight_hourly.csv`: test period, hours 5..19. target_ts, target_date, hour, sun_forecast, sun_satellite (may be NaN), sun_rajasthan, sun_gujarat, sun_tamil_nadu (forecasts by site).
- `sunlight_daily.csv`: one row per target day, 2024-01-16..2025-06-24. target_date, period (development|test), sun_forecast, sun_satellite (daylight means, W/m2), gen_mw (daylight mean of eligible readings), gen_rel (gen_mw / trailing 7-day level known at issue, 1 = like the last week), sun_rel (sun_forecast / mean forecast for days T-2..T-8, 1 = like the last week).
- `sunlight_skill.csv`: site (rajasthan|gujarat|tamil_nadu|mean of 3), period, method (GFS forecast|persistence (2 days earlier)), n, mae, bias, rmse, corr, mean_obs. Daylight hours 6..18, against satellite.
- `sunlight_link.csv`: period, n_days, corr, slope (gen_rel per unit sun_rel), lo, hi (95% block bootstrap for corr).
- `sunlight_ladder.csv`: step, label, model_family (ridge|hgb), mae, n, note. Steps: baseline, lags, lags_forecast_sun (GFS), lags_perfect_sun (satellite sunlight for the target day itself: an ORACLE that nobody could have, shows how much error better sunlight forecasts at these points could remove).
## Literature -> docs/literature.csv
theme, citation, year, url, finding (one plain sentence), relevance (one plain sentence), checked (full text|abstract|record only).

## Model experiment -> artifacts/tables/ (rules in docs/experiment_plan.md; 2025 numbers are a follow-up comparison, not a fresh blind test)
- `experiment_leaderboard.csv`: model, label, features (lags|weather3|weather8), features_label, params, cv_mae (tuning folds, Jul-Oct 2024), valid_mae (Nov-Dec 2024), valid_rank, selected (True for the single winner, lowest valid_mae), test_mae (2025), test_rank, test_skill (vs scaled persistence), test_mae_refit (2025, model refitted at the start of each month on all data then available), n_configs. Simple rules appear with features = none.
- `experiment_vs_winner.csv`: model, features, other_minus_winner_mw, lo, hi (test period, 95% 7-day block bootstrap; interval above 0 = winner better).

## Electricity price link -> artifacts/tables/ (rules in docs/market_plan.md; IEX day-ahead price, Rs/MWh, to 31 May 2025)
- `market_profile.csv`: year, hour, mean, median (price by hour of day).
- `market_association.csv`: period (2024|2025|all), price (price_solar = 10-15 h | price_evening = 18-23 h | discount), driver (sun = forecast sunlight | solar = recorded output), n_days, corr, lo, hi. All as log ratios to the week before.
- `market_regression.csv`: price, term (sunlight|demand|wind|weekend|intercept), coef, se, lo, hi, n_days, r2. Sunlight coef is an elasticity: % price change per 1% more sunlight than last week, holding demand, wind and weekend fixed.
- `market_prediction.csv`: model, n_days, mae_rs_per_mwh, mean_price, minus_sunlight_model, lo, hi (positive = the model with sunlight is better), Jan-May 2025.
- `market_daily.csv`: date plus the daily series; `artifacts/market.json`: weather availability before bids close.

## Simulated paths -> artifacts/tables/ (rules in docs/paths_plan.md; 2025 is a follow-up comparison)
- `paths_scores.csv`: period (valid|test), model, label, n_days, energy, variogram, hourly_crps, mean_crps, mean_cover80, mean_width80, ramp_crps, ramp_cover80, ramp_width80, selected. mean = daylight average, ramp = largest hour-to-hour change, both MW.
- `paths_vs_independent.csv`: period, model, score, gain (positive = better than drawing hours independently), lo, hi, gain_share.
- `paths_daily.csv`: 2025 days: target_date, model, actual_mean, actual_ramp, mean_q10/50/90, ramp_q10/50/90.

## Timing correction and blind test
- `artifacts/` = original frozen study (labels assumed centred on the hour). `artifacts/corrected/` = same files, same rules, corrected timing (label h = mean of h:00 to h+1:00 IST). **Use `artifacts/corrected/` for every display**; the original appears only where the two are compared.
- `artifacts/blind/` = one scoring on 25 June 2025 - 2 November 2026 (rules: docs/blind_test_plan.md). `summary.json`: first, last, days, days_scored, hours_scored, dropped{}, winners{}, mean_output_mw, max_output_mw.
  - `predictions.parquet`: target_ts, target_date, hour, issue_ts, daylight, y_raw, eligible, has_weather, flags, p__persistence, p__median7, p__scaled_persistence, p__{ridge_lag|ridge_wx|hgb_lag|hgb_wx|hgb_wx8|winner}@{original|corrected}, p__winner_monthly@corrected (secondary), q__{hgb_lag|hgb_wx}__{10|20|33|50|90}@{variant} (calibrated), qraw__ likewise (uncalibrated).
  - `tables/point_metrics.csv`: rows_set (all | monsoon (June-September) | other months | 2025Q2 ...), model, n, n_days, mae, rmse, bias, ramp_mae, skill, mae_share (MAE / mean output), mean_output.
  - `tables/bootstrap.csv`: group (a weather vs lag-only | b vs simple rule | c corrected vs original | secondary), a, b, block_days, mean_diff_mw (positive = b better), lo, hi, skill, skill_lo, skill_hi.
  - `tables/quantile_metrics.csv`: variant, model, calibrated, pinball_mean, coverage80, width80_mean, below10, above90. `tables/paths_scores.csv`, `paths_vs_independent.csv`: as for simulated paths.
