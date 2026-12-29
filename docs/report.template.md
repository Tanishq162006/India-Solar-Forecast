---
title: "From tomorrow's sunlight to tomorrow's power: day-ahead forecasting of India's national solar generation"
author: "{{ author }}"
date: "{{ build_date }}"
rights: "© 2026 {{ author }}. All rights reserved."
---
<!-- Rendered by scripts/build_report.py. Edit docs/report.template.md and docs/results_prose.md, not docs/report.md. -->

## Abstract

Can a weather forecast available the evening before improve on what past generation alone tells us about India's solar output? I forecast national generation for each hour of day $D+1$ at {{ cfg.issue_hour_ist }}:00 on day $D$. I used only 2024 data to select and fit the frozen models. I evaluated the original models from {{ day(cfg.splits.test[0]) }} to {{ day(cfg.splits.test[1]) }}, then conducted a single blind test covering {{ num(blind().days_scored) }} later days, {{ day(blind().first) }} to {{ day(blind().last) }}, under rules written beforehand.
{% set bt_w = bb('scaled_persistence', 'winner@corrected') %}{% set bt_g1 = bb('hgb_lag@corrected', 'hgb_wx@corrected') %}{% set bt_g2 = bb('ridge_lag@corrected', 'ridge_wx@corrected') %}{% set bt_m = bp('winner_monthly@corrected') %}
The forecast with the lowest validation error averaged eight models using weather forecasts from eight locations. In the blind test, its daylight mean absolute error (MAE) was {{ mw(bp('winner@corrected').mae) }} MW, {{ pct(bt_w.skill) }} below scaled persistence (95% interval {{ pct(bt_w.skill_lo) }} to {{ pct(bt_w.skill_hi) }}). Adding weather to otherwise identical models cut error by {{ pct(bt_g1.skill) }} for boosted trees and {{ pct(bt_g2.skill) }} for ridge regression, roughly half the gain seen in the first test or less. Models given only past output did not clearly beat the simple rule in either test. The eight-model average lost its advantage over scaled persistence in some quarters of 2026. Refitting each month raised its overall advantage to {{ pct(bt_m.skill) }}. Simulating whole days with linked hourly errors gave far more realistic ranges for the daily average and for sudden ramps than treating hours separately. In a hypothetical scheduling exercise, I show how a developer can bear less of the loss from a forecast error even when the total loss stays the same.

## 1. Motivation

Electricity supply has to match demand at every moment, but decisions about reserves, thermal generation and market bids are largely made before operators know how much solar power will be available. I separate the problem into two steps. How well can we forecast tomorrow's sunlight by the evening before delivery? And how much does that forecast add to what past generation already tells us about tomorrow's output?

In an earlier paper [1], I argued that solar expansion in India can contribute to decarbonisation while distributing its costs unevenly. I questioned whether the debate over private participation gave enough attention to the rules governing the relationship between public and private actors (pp. 10–11). For instance, a long-term power purchase agreement can give a developer greater certainty about revenue (pp. 3–5). That still leaves open who bears the cost when generation falls short of schedule.

Meadows [2] ranks information flows sixth and rules fifth among places to intervene in a system, with a lower number indicating greater leverage. I find this distinction useful here. A better forecast changes the information available when a schedule is set. A rule determines who pays when that schedule turns out to be wrong. In Sections 4 to 7, I test whether forecast weather improves estimates of generation. In Section 8, I hold the schedule fixed to examine what a change in the sharing rule alone can accomplish.

## 2. Prior work

Indian control rooms already use solar forecasts. Joshi and Inskeep [3] report that Renewable Energy Management Centres combined three external forecasts with their own. Under the 2024 central regulations, wind and solar sellers covered by the rules face less favourable settlement rates as their deviations from schedule cross specified thresholds [4]. How much flexibility operators have also matters. A national modelling study found that 100 GW of solar and 60 GW of wind could be balanced with little energy discarded, assuming better access to existing flexibility and the planned expansion of the grid [5].

For sunlight, numerical weather prediction beats persistence from the first day ahead at sites in North America and Europe [6], but its errors are systematic. In a US study of forecasts within the day, GFS tended to predict clear skies too often and to overestimate sunlight [7]. The scale of the comparison matters for a national forecast. For day-ahead sunlight in Germany, relative root mean square error was 36% at individual stations and 13% for the country as a whole [8]. At a 250 MWp park in southern India, a power forecast based on the European weather model beat a blend of climatology and persistence, and combining it with a forecast based on an Indian weather model did best [9].

Boosted trees and random forests were almost tied for first place across 152 Dutch systems [10], while kernel ridge regression and a neural network led at 16 Hungarian plants. The Hungarian results also show how much the choice of predictors matters: adding the sun's position and processed sunlight values reduced root mean square error by 13.1% [11]. I therefore compare each model with and without weather before drawing conclusions about the choice of algorithm. The choice of baseline also affects how large an improvement appears. Yang [12] recommends an optimal mix of climatology and persistence. This study uses the best of three simpler rules, so its skill scores are not directly comparable with those that follow that advice.

Quantile regression [13] and gradient boosting [14] supply the range forecasts, which should be as narrow as calibration allows [15]. Conformal adjustment [16] can restore coverage, but its usual guarantee assumes that past and future data are exchangeable and may not hold when they are not [17]. On Dutch solar data, the best variant, which matched forecasts to similar conditions, improved a score for interval forecasts by 14% over linear quantile regression [18]. Adaptive versions update as conditions change [19].

Two studies come closest to this one. Kovi and Perla [20] apply boosted quantile regression to past generation alone and report that calibration improved coverage but widened intervals substantially. I could verify this only from the abstract. Their reference list suggests they may have used the same underlying Indian generation data [21], but I could not confirm the version, processing or test period. Agrawal [22], a public code project without peer review, uses the same dataset and test months. The boosted-tree model selected there, which uses no weather, reduced day-ahead MAE by 1.4% relative to a seasonal baseline. In a separate comparison using LightGBM, adding archived weather reduced MAE by 10.5%. Agrawal treats that gain as optimistic because the archive combines forecasts made only a short time ahead. Both figures cover all hours of the day, so I do not compare them directly with the daylight scores in this paper.

Agrawal's result raises a question about timing. Would the improvement persist if I used only weather files that I could establish were available by the evening before delivery? I use archive timestamps to check availability, compare otherwise identical models with and without weather, freeze the choices before scoring and resample blocks of days to estimate uncertainty [23]. The full review is in `docs/literature_review.md`.

## 3. Data and provenance

### 3.1 Generation readings

The target is the `Solar (MW)` column of a public workbook by Mukherjee, Kalita and Kumar [21] (CC BY 4.0), attributed by its authors to the North-Eastern Regional Load Despatch Centre, Grid-India. The study uses {{ num(audit.rows) }} hourly rows from {{ day(audit.first) }} to {{ day(audit.last) }}, verified against the publisher's checksum. The dataset page states neither the time zone nor whether a reading is an instantaneous value or an hourly average. Its description also gives an end date (December 2023) that differs from its title (June 2025). After the first test, I checked which time zone and averaging convention best fit the readings. Against 15-minute Grid-India readings [28] on 2,948 daylight hours from November 2024 to June 2025, a value labelled $h$ matches the mean from $h$:00 to $h{+}1$:00 IST with a median absolute difference of 47 MW. Shifting that window by 15 or 30 minutes in either direction increased the difference more than tenfold. Results are reported in MW, and readings are not summed into energy.

Every hour has exactly one reading. However, a complete record can still include hours when the meter appears to have stopped updating. In the hours {{ hours(cfg.eligibility.night_hours) }}, when the sun is down across India, {{ num(audit.flags.night_implausible) }} readings exceed {{ num(cfg.eligibility.night_max_mw) }} MW, and the largest is {{ mw(audit.max_night_reading_mw) }} MW against a maximum of {{ mw(audit.max_mw) }} MW for the whole series. Another {{ num(audit.flags.stuck) }} readings above {{ num(cfg.eligibility.stuck_min_mw) }} MW repeat the previous or next value exactly. The longest such run holds {{ mw(stuck.mw) }} MW for {{ stuck.hours }} consecutive hours from {{ stamp(stuck.start) }}. These are treated as stale telemetry. A trailing rule also flags {{ num(audit.flags.spike) }} readings above {{ cfg.eligibility.spike_ratio }} times the previous {{ cfg.eligibility.spike_window_days }}-day maximum for that hour plus {{ num(cfg.eligibility.spike_offset_mw) }} MW. Some flags overlap. Together they identify {{ num(audit.flags.implausible) }} hours. Separately, {{ num(audit.negative) }} readings ({{ num(audit.negative_pct, 2) }}%) are negative, down to {{ num(audit.min_mw, 2) }} MW.

The rules were set from 2024 data before any 2025 score was computed. Flagged and negative readings are not scored. In the model inputs, flagged readings are treated as missing and negatives as zero. Raw values are never altered, and Section 6 repeats the scoring with the exclusions relaxed. Of {{ num(summary.test_daylight_rows) }} daylight hours in the test period, {{ num(summary.test_eligible_daylight) }} are eligible.

### 3.2 Weather forecasts

{% if wx -%}
Forecasts come from the NOAA Global Forecast System (GFS) 0.25° operational archive [24]. Only the 00 UTC run of day $D$ is used, which starts 12.5 hours before the issue time. Fields are surface downward shortwave radiation, total cloud cover and 2 m temperature at {{ cfg.weather.sites_primary | length }} points ({{ sites(cfg.weather.sites_primary) }}). I use these locations as unweighted proxies for national conditions. An exploratory variant adds {{ cfg.weather.sites_extended | length }} more.

GFS radiation is an average since the start of a six-hour window, so for lead $k$ in a window starting at $b$ the hourly mean is recovered as $(k-b)A_k-(k-1-b)A_{k-1}$. The original models matched label $h$ to the hour centred on it. That was half an hour early, so a corrected set, trained under the same rules, averages the two forecast hours that each label straddles (Section 7). Of {{ num(weather.days) }} target days requested, {{ num(weather.complete) }} passed every integrity check, and for {{ num(weather.evidenced) }} the archive's own timestamps show the files in place before the issue time. A failed day is dropped whole, by a rule fixed before scoring. {{ num(summary.test_weather_days) }} of {{ summary.test_days }} test days have weather.

NASA POWER hourly surface shortwave radiation at the same points [25], derived from the CERES satellite product, serves as a check on the forecasts. It is an estimate, not a ground measurement, and it is never an input to a forecast.
{%- else -%}
The plan was to use the 00 UTC run of the NOAA Global Forecast System [24]. The weather data gate has the status "{{ summary.weather_gate }}", so this report contains no weather-model results.{% endif %}

## 4. Problem and models

### 4.1 Timing and notation

The forecast for day $D+1$ is issued at {{ cfg.issue_hour_ist }}:00 on day $D$. Since the publication delay is undocumented, I assume a delay of {{ cfg.reporting_lag_hours }} hours and use only complete days. The newest usable day is therefore $D-1$, two days before the target. The code checks this for every row and stops if it fails.

Let $y_{d,h}$ be the reading on day $d$ at hour $h$, $T=D+1$ the target day, $H$ the {{ cfg.daylight_hours | length }} daylight hours {{ hours(cfg.daylight_hours) }}, and $\bar y_d$ the mean of $y_{d,h}$ over $H$. The scale is the trailing 7-day daylight mean, $S_T=\tfrac17\sum_{j=2}^{8}\bar y_{T-j}$, up to missing readings. It follows growth in capacity using past data only, and is not a capacity factor.

### 4.2 Forecasting models

Three simple forecasts serve as references. With $m_{T,h}$ the median of $y_{T-2,h},\dots,y_{T-8,h}$:

$$\hat y^{\text{pers}}_{T,h}=y_{T-2,h},\qquad \hat y^{\text{med}}_{T,h}=m_{T,h},\qquad \hat y^{\text{scaled}}_{T,h}=m_{T,h}\,\bar y_{T-2}/S_T .$$

Persistence falls back on $m_{T,h}$ when the reading is flagged. The ratio $\bar y_{T-2}/S_T$ compares only hours present on both sides, and is set to 1 when fewer than 7 are usable. The baseline for skill is whichever of the three had the lowest MAE on 2024 validation folds, which was {{ name(baseline) | lower }}.

The first learned model is ridge regression. For each hour separately, with standardised predictors $x$, it solves

$$\min_{\beta_0,\beta}\ \sum_{t}\bigl(y_t/S_t-\beta_0-x_t^\top\beta\bigr)^2+\lambda\lVert\beta\rVert_2^2 .$$

The penalty $\lambda$ shrinks coefficients of correlated lags and does not apply to the intercept.

The second is gradient boosting for quantiles. For level $\tau$ the pinball loss is $\rho_\tau(u)=\max\{\tau u,(\tau-1)u\}$, whose expected value is minimised by the conditional $\tau$-quantile [13, 29]. Boosting builds $f_\tau$ as a sum of small regression trees that reduces

$$\sum_t S_t\,\rho_\tau\bigl(y_t/S_t-f_\tau(x_t)\bigr)=\sum_t\rho_\tau\bigl(y_t-S_tf_\tau(x_t)\bigr),$$

so the weights make the training loss an MW loss. The levels are 0.10, 1/5, 1/3, 0.50 and 0.90. The median serves as the point forecast.

Both families receive the same lag inputs: readings {{ cfg.features.lag_days | join(', ') }} days before the target, trailing means over {{ cfg.features.roll_days | join(', ') }} days, 7-day median and range, recent daily levels, and solar elevation. Day of year is left out, because one training year is too little to learn a seasonal cycle. Trees also receive the hour. Weather versions add the forecast fields and their departure from earlier forecasts at the same lead. Rows, tuning grids and targets are identical, so the difference between paired models is the weather input. The models cover hours {{ cfg.model_hours[0] }} to {{ cfg.model_hours[-1] }}. For other hours I use $m_{T,h}$. Forecasts are clipped at zero.

### 4.3 Calibrating the ranges

Separately fitted quantiles can cross, so I sort them within each hour, following the idea of rearrangement in Chernozhukov et al. [26]. Residuals $r_i=(y_i-\hat q_{\tau,i})/w_i$ are then computed on {{ day(freeze.calibration_dates[0]) }} to {{ day(freeze.calibration_dates[1]) }}, with $w=\max(m,0.05\,S)$, and $\delta_\tau$ is the $\lceil(n+1)\tau\rceil$-th smallest of the $n={{ num(freeze.n_calibration_rows, tex=True) }}$ residuals. The calibrated quantile is $\hat q_\tau+w\,\delta_\tau$, sorted again. This one-sided shift per level is related to, but not the same as, the interval method in [16]. The coverage guarantee in [16] assumes exchangeable data. I would question that assumption here. Hourly solar output is autocorrelated and seasonal, yet I apply winter residuals to spring and summer. I therefore measure the coverage of the adjusted quantiles directly (see also [17]).

## 5. Validation design

I chose the hyperparameters and baseline by expanding-window validation on {{ months(cfg.cv_fold_months) }}, leaving out the day before each fold. The chosen models were refitted on {{ day(freeze.fit_dates[0]) }} to {{ day(freeze.fit_dates[1]) }} and calibrated as above. Models, configuration and code were then hashed (model file `{{ freeze.models_sha256[:12] }}`) before the test period was scored. A first scoring attempt stopped on an internal check before showing any score. It exposed a bug in how a day without readings was handled. The bug was fixed for all dates, and the models were retrained on 2024 data and frozen again (`docs/decisions.md`, item 8).

{% set cv = freeze.cv_mae %}On the 2024 folds the simple rules had an MAE of {{ mw(cv.persistence) }} MW (persistence), {{ mw(cv.median7) }} MW (7-day median) and {{ mw(cv.scaled_persistence) }} MW (scaled persistence).{% if wx %} Weather lowered the error of ridge from {{ mw(cv.ridge_lag) }} to {{ mw(cv.ridge_wx) }} MW and that of boosted trees from {{ mw(cv.hgb_lag) }} to {{ mw(cv.hgb_wx) }} MW.{% endif %} The selected settings are in `artifacts/freeze.json`.

The primary measure is MAE over eligible daylight hours, with skill $1-\text{MAE}/\text{MAE}_{\text{baseline}}$. Bias is forecast minus actual, and ramp MAE is the error in hour-to-hour changes. Hours within a day are dependent, so models are compared with a moving-block bootstrap [23] on whole days: {{ num(cfg.bootstrap.reps) }} resamples of {{ cfg.bootstrap.block_days }}-day blocks, using the same days for both models and percentile intervals. Blocks of {{ cfg.bootstrap.sensitivity_blocks | join(' and ') }} days are a check. The intervals describe sampling variation within this one test period, not other years.

`docs/decisions.md` logs the design changes made during development. I judged these changes on the same 2024 folds, which makes the validation errors somewhat optimistic. None of these decisions used the test period.

## 6. Results

### 6.1 First test: does forecast sunlight help?

I first report the models as I froze them before seeing any 2025 scores, including the original timing of the weather inputs.

{{ table_points() }}
{% if wx %}
{% if point(baseline, 'all').n == point(baseline, 'common').n -%}
Weather data were available for all {{ summary.test_days }} test days, although {{ summary.test_days - point(baseline, 'common').n_days }} had no usable daylight readings.
{%- else -%}
Table {{ tabno('points') }} uses only days with weather data. On all {{ num(point(baseline, 'all').n) }} eligible daylight hours, MAE is {{ mw(point(baseline, 'all').mae) }} MW for the baseline, {{ mw(point('ridge_lag', 'all').mae) }} MW for lag-only ridge and {{ mw(point('hgb_lag', 'all').mae) }} MW for lag-only trees.
{%- endif %}
{% endif %}
<!-- interpretation of the main results: docs/results_prose.md -->
{% include "results_prose.md" %}
{% if wx %}
### 6.2 From sunlight to generation

I added this analysis and the next after seeing the 2025 scores. Both use the corrected timing explained in Section 7 and leave the original frozen models unchanged.

{% set g = sun('sunlight_skill', site='mean of 3', period='test', method='GFS forecast') %}{% set pz = sun('sunlight_skill', site='mean of 3', period='test', method='persistence (2 days earlier)') %}{% set ag = sun('sunlight_anomaly', period='test', method='GFS forecast') %}{% set ap = sun('sunlight_anomaly', period='test', method='persistence') %}{% set k = sun('sunlight_link', period='test') %}
If GFS helped predict generation, how well did it predict sunlight itself? Averaged over the three points, GFS sunlight in 2025 was {{ num(g.bias) }} W/m² too high against the satellite estimate, and its hourly MAE ({{ num(g.mae) }} W/m²) was larger than that of simply repeating the value from two days earlier ({{ num(pz.mae) }} W/m²). The generation models also use changes in sunlight relative to the previous week. When I compared these daily changes, the correlation between GFS and the satellite estimate was {{ num(ag.corr, 2) }}, against {{ num(ap.corr, 2) }} for persistence. A model can learn to correct a persistent bias. It would have more difficulty accounting for a change in sunlight that the forecast missed altogether.

These changes were also associated with changes in national output. Daily generation relative to the previous week had a correlation of {{ num(k.corr, 2) }} with forecast sunlight on the same scale ({{ num(k.lo, 2) }} to {{ num(k.hi, 2) }}, {{ k.n_days }} days), although the sunlight comes from only three points.

{% set l1 = sun('sunlight_ladder', step='lags', model_family='ridge').mae %}{% set l2 = sun('sunlight_ladder', step='lags_forecast_sun', model_family='ridge').mae %}{% set l3 = sun('sunlight_ladder', step='lags_perfect_sun', model_family='ridge').mae %}
To estimate how much a better sunlight forecast might help, I gave the frozen models the satellite estimate for the target day itself. This information would be unavailable at the time of forecasting. The error of ridge falls from {{ mw(l1) }} MW with past output only to {{ mw(l2) }} MW with the real forecast and {{ mw(l3) }} MW with the satellite estimate. By this comparison, the actual forecast delivers {{ pct((l1 - l2) / (l1 - l3)) }} of the improvement obtained with the satellite estimate. The satellite values are estimates with errors of their own, so exact sunlight might help more. The remaining {{ mw(l3) }} MW of error could reflect conditions in other regions, curtailment, plant availability, dust, measurement errors or limitations of the model itself.

### 6.3 Which kind of model works best?

The experiment followed rules written before it was run (`docs/experiment_plan.md`). Each of {{ exp().n_types }} model types, with at most eight settings, was tuned on {{ months(cfg.cv_fold_months) }}, refitted, and compared on {{ num(exp().winner.n_valid) }} daylight hours from November and December 2024. I selected the model with the lowest validation error. Since I already knew how the first models performed in 2025, I treat the 2025 column as a follow-up comparison.

{{ table_experiment() }}

{{ exp().winner_text | capitalize }} had the lowest validation MAE. Its MAE was {{ mw(exp().winner.test_mae) }} MW in 2025, {{ pct(exp().winner.test_skill) }} below the baseline. {% if exp().winner.test_rank > 1 %}It ranked {{ exp().winner.test_rank }} of {{ exp().n }} in 2025. The leader, {{ exp().best_text }}, was {{ mw(exp().winner.test_mae - exp().best.test_mae) }} MW lower, a gap whose interval includes zero. {% endif %}Of the {{ exp().n_wx8 - 1 }} other learned models with weather at eight places, {{ exp().n_tied }} were statistically indistinguishable from the validation winner. Without weather, no learned model beat the baseline in 2025. I therefore see stronger evidence for the value of the inputs than for preferring any one algorithm.

Moving from three to eight weather points lowered the 2025 error of the average by {{ mw(exp().avg3 - exp().winner.test_mae) }} MW, and refitting each month lowered it to {{ mw(exp().winner.test_mae_refit) }} MW. Some selected settings lie at the edge of their grids, so further tuning could shift individual entries, and with {{ exp().n - 1 }} comparisons a few intervals may exclude zero by chance.


{{ fig('experiment', 'Validation error (2024) against 2025 error for every model and input set, corrected timing.', run='corrected/') }}

### 6.4 Do simulated paths describe the whole day better?

Hourly quantiles say nothing about how errors at 10:00 and 11:00 move together, yet the daily average and sudden ramps depend on it. Following rules written beforehand (`docs/paths_plan.md`), the relative error $X_t$ of the winning forecast was modelled as a mean-reverting Ornstein–Uhlenbeck process, $dX_t=-\theta X_t\,dt+\sigma\,dW_t$, with a spread that varies by hour and forecast cloud. {{ num(paths().paths) }} daylight paths were drawn for each day. The parameters come from out-of-sample 2024 errors, and the entry was chosen by energy score on November and December 2024.

{{ table_paths() }}

{% set w = paths().selected %}{% set g = path_gain(w, 'energy') %}{% set rp = path_gain(w, 'ramp_crps') %}{% set mn = path_gain(w, 'mean_crps') %}{% set ts = sun('paths_scores', period='test', model=w) %}{% set ti = sun('paths_scores', period='test', model='independent') %}
On average, half of a forecast deviation fades in about {{ num(paths().test.half_life_hours, 0) }} hours. The validation winner lets the spread follow recent forecast errors, using only errors known at the issue time. On {{ ts.n_days }} complete days of 2025 it lowered the energy score by {{ pct(g.gain_share) }} against drawing each hour separately, and the continuous ranked probability score (CRPS) of the largest hourly change by {{ pct(rp.gain_share) }}. For the daily average the 2025 gain of {{ pct(mn.gain_share) }} is uncertain (its interval includes zero), but the 80% interval covered {{ pct(ts.mean_cover80) }} of outcomes, against {{ pct(ti.mean_cover80) }} for independent hours. Coverage of the largest hourly change rose from {{ pct(ti.ramp_cover80) }} to {{ pct(ts.ramp_cover80) }}, still short of 80%.

Drawing hours independently exaggerates swings in output. I would therefore interpret the improvement for ramps as a measure of what we lose by ignoring the relationship between hours. It tells us little about how this method compares with best practice. A Gaussian copula performed similarly on most measures, suggesting that linking hours and updating the spread mattered more than the particular process I chose. A version that switches between calm and volatile regimes did not beat the adaptive version in validation and was not kept.
{% endif %}
## 7. Blind test on unseen data

### 7.1 Design

Since I knew the first test scores when I designed Sections 6.2 to 6.4, I needed a separate period to assess whether the results held up. The period from {{ day(blind().first) }} to {{ day(blind().last) }} had not been used for any forecast, choice or score. I specified the rules, systems and comparisons in advance (`docs/blind_test_plan.md`), hashed the models and code, and scored the period once.

The first models matched weather half an hour early (Section 3). A corrected set was trained on 2024 data with the same grids, splits and rules. On the first test the change was small: ridge with weather moved from {{ mw(point('ridge_wx', 'common').mae) }} to {{ mw(corpoint('ridge_wx').mae) }} MW and boosted trees from {{ mw(point('hgb_wx', 'common').mae) }} to {{ mw(corpoint('hgb_wx').mae) }} MW. Both sets were scored here.

I estimated hourly output from a public compilation of 15-minute Grid-India readings [28] and screened it by rules fixed beforehand. All {{ num(blind().days) }} weather runs were complete and published before the issue time. Of {{ num(blind().daylight_rows) }} daylight hours, {{ num(blind().hours_scored) }} were scored. The rest had unusable or negative readings. Mean output was {{ mw(blind().mean_output_mw) }} MW, against {{ mw(summary.mean_daylight_mw) }} MW in the first test, which helps explain why absolute errors in MW were larger in the blind test.

<!-- keep 12 lines -->

### 7.2 Results

{{ table_blind() }}

{% set bt_o = bb('scaled_persistence', 'winner@original') %}{% set bt_q2 = bp('winner@corrected', '2026Q2') %}{% set bt_q4 = bp('winner@corrected', '2026Q4') %}{% set bt_mo = bp('winner@corrected', 'monsoon (June-September)') %}{% set bt_ot = bp('winner@corrected', 'other months') %}{% set bt_mm = bb('winner@corrected', 'winner_monthly@corrected') %}
Adding weather again reduced error for both model types, although by less than in the first test. For these paired comparisons, all intervals based on 7-day blocks excluded zero, only narrowly in the case of ridge with the original timing. With corrected timing, adding weather cut {{ mw(bt_g1.mean_diff_mw) }} MW from boosted trees (95% interval {{ mw(bt_g1.lo) }} to {{ mw(bt_g1.hi) }}) and {{ mw(bt_g2.mean_diff_mw) }} MW from ridge ({{ mw(bt_g2.lo) }} to {{ mw(bt_g2.hi) }}). That is {{ pct(bt_g1.skill) }} and {{ pct(bt_g2.skill) }}, against {{ pct(corboot('hgb_lag', 'hgb_wx').skill) }} and {{ pct(corboot('ridge_lag', 'ridge_wx').skill) }} in the first test. Lag-only models again could not be separated from scaled persistence.

I selected the eight-model average using 2024 data. It ranked third of 32 systems in the first test. In the blind test it had the lowest error of all systems fitted once, {{ pct(bt_w.skill) }} below scaled persistence. The original-timing version did equally well ({{ pct(bt_o.skill) }}). I would hesitate to attribute this result to the number of locations. Extending coverage from three to eight locations helped boosted trees in validation but failed to do so in the blind test. Correcting the timing helped ridge, increased error for the eight-location trees and made no clear difference to the other two weather forecasts.

The overall result also conceals how much the advantage of the eight-model average declined over time. Its skill was {{ pct(bp('winner@corrected', '2025Q3').skill) }} in the third quarter of 2025 but {{ pct(bt_q2.skill) }} in the second quarter of 2026 and {{ pct(bt_q4.skill) }} from 1 October to 2 November 2026. Refitting at the start of each month, a secondary analysis named in advance, cut error by a further {{ pct(bt_mm.skill) }} ({{ pct(bt_mm.skill_lo) }} to {{ pct(bt_mm.skill_hi) }}) and kept skill positive in every quarter. Output was higher in this period than in the first test, which is consistent with growing capacity. That may help explain why the original models lost accuracy relative to scaled persistence, although I did not test that explanation.

{{ fig('blind_quarters', 'Blind test: error relative to the simple rule by quarter, for the same model fitted once on 2024 data or refitted each month. Hollow points mark partial quarters.') }}

During the monsoon, from June to September, the MAE of the eight-model average was {{ pct(bt_mo.mae_share) }} of mean output, against {{ pct(bt_ot.mae_share) }} in other months. Even in these harder months, its error was {{ pct(bt_mo.skill) }} below that of scaled persistence.

{% set bt_r0 = bq('hgb_wx', False) %}{% set bt_r1 = bq('hgb_wx', True) %}{% set bt_ia = bpath('independent') %}{% set bt_ad = bpath('ou_adaptive') %}
The one-off calibration again widened the hourly bands and raised pinball loss ({{ mw(bt_r0.pinball_mean) }} to {{ mw(bt_r1.pinball_mean) }} MW), while coverage rose from {{ pct(bt_r0.coverage80) }} to {{ pct(bt_r1.coverage80) }}. The 80% intervals from simulated paths covered {{ pct(bt_ad.mean_cover80) }} of daily averages and {{ pct(bt_ad.ramp_cover80) }} of largest hourly changes on {{ num(bt_ad.n_days) }} complete days, against {{ pct(bt_ia.mean_cover80) }} and {{ pct(bt_ia.ramp_cover80) }} when hours were drawn separately.

## 8. Scheduling under unequal costs

Suppose a schedule $s$ is fixed before output $Y$ is known, with loss

$$L(s,Y)=c_s\max(s-Y,0)+c_e\max(Y-s,0).$$

The first term is a shortfall, where less is delivered than scheduled, and the second an excess. If $Y$ has a continuous distribution function $F$, then $\tfrac{d}{ds}\mathbb E\,L=c_sF(s)-c_e\{1-F(s)\}$, which is zero at $F(s^*)=c_e/(c_s+c_e)$. The best schedule is that quantile of the forecast distribution. When shortfall costs 1, 2 or 4 times as much as excess, the levels are 1/2, 1/3 and 1/5, so a costlier shortfall calls for a lower schedule. The ratios are illustrative and do not come from any tariff or regulation.

{{ table_scheduling() }}
{% if wx %}{% set ph = posthoc(4, 'raw quantile') %}
At both unequal cost ratios, scheduling at the prescribed calibrated quantile led to a larger loss than scheduling at the calibrated median. The formula identifies which quantile to use, but how well can we estimate it? The winter adjustment had pushed the lower quantiles too low. As a diagnostic added after seeing the scores, the uncalibrated quantile cuts the 4:1 loss by {{ pct(ph.reduction_vs_baseline) }} against the baseline ({{ pct(ph.lo) }} to {{ pct(ph.hi) }}). I suspect the problem lies in calibration, but this explanation needs to be tested on new data.
{% endif %}
Who bears the loss is a separate question. Let a developer carry shares $\alpha_s,\alpha_e\in[0,1]$ of the shortfall loss $L_s$ and excess loss $L_e$, and the buyer or grid carry the rest:

$$\underbrace{\alpha_sL_s+\alpha_eL_e}_{\text{developer}}+\underbrace{(1-\alpha_s)L_s+(1-\alpha_e)L_e}_{\text{buyer/grid}}=L_s+L_e .$$

A better forecast can change the schedule and hence the total loss. Once the schedule and output are fixed, however, the total is independent of $\alpha$.

As an example, take the 2:1 schedule set at the calibrated quantile of {{ 'boosted trees with weather' if wx else 'lag-only boosted trees' }}. Its loss is {{ mw(alloc(1, 1).total) }} weighted MW per daylight hour. A developer who carries all of it bears {{ mw(alloc(1, 1).developer) }}, one who shares it equally bears {{ mw(alloc(0.5, 0.5).developer) }}, and one who carries only the shortfall bears {{ mw(alloc(1, 0).developer) }}. In each case, whatever the developer saves, the buyer or grid assumes. Counting the developer's saving as a gain for the system would overlook who now bears that loss.

{% if market_ready() %}## 9. Link to the electricity price

Does a forecast that helps predict generation also help predict the price of electricity? The Indian Energy Exchange (IEX) runs a day-ahead auction for electricity delivered the next day [30]. I use the IEX prices compiled by Ullah et al. [27]. The analysis follows rules written beforehand (`docs/market_plan.md`) and covers delivery days to {{ day(market().last_day) }}. The weather run used here was complete by 10:00 IST on all {{ market().days_checked }} days checked, before day-ahead bidding closes at 11:00 [31]. A bidder could have used those files, but the generation forecast I issue at {{ cfg.issue_hour_ist }}:00 would have arrived too late. `docs/market_link.md` compares other instruments, including electricity futures and exchange shares.

{% set v = sun('market_profile', year=2025, hour=13)['mean'] %}{% set e = sun('market_profile', year=2025, hour=19)['mean'] %}{% set a = sun('market_association', period='all', price='price_solar', driver='sun') %}{% set r = sun('market_regression', price='price_solar', term='sunlight') %}{% set re = sun('market_regression', price='price_evening', term='sunlight') %}{% set d = sun('market_regression', price='price_solar', term='demand') %}{% set pr = sun('market_prediction', model='Past prices') %}{% set ps = sun('market_prediction', model='Past prices + forecast sunlight') %}
From January to May 2025 the average price was Rs {{ num(v) }}/MWh for the hour from 13:00 and Rs {{ num(e) }}/MWh for the hour from 19:00. This pattern is consistent with solar supply lowering midday prices, though demand also varies over the day.

The relationship is harder to see when I compare one day with another. Relative to the week before, forecast sunlight and the solar-hour price are almost uncorrelated ({{ num(a.corr, 2) }}; {{ num(a.lo, 2) }} to {{ num(a.hi, 2) }}). With demand, wind and weekends held fixed, 10% more sunlight goes with a price about {{ num(-10 * r.coef, 1) }}% lower ({{ num(-10 * r.hi, 1) }}% to {{ num(-10 * r.lo, 1) }}%). I find no comparable association in the evening ({{ num(re.coef, 2, True) }}; {{ num(re.lo, 2, True) }} to {{ num(re.hi, 2, True) }}). Demand matters far more, with a coefficient of {{ num(d.coef, 1) }}. I would be cautious about drawing a causal conclusion from this association. There is also a practical limitation. The adjustment uses recorded demand, which bidders do not know in advance.

To see what a bidder could have predicted, I first used past prices alone. This model had an MAE of Rs {{ num(pr.mae_rs_per_mwh) }}/MWh on {{ pr.n_days }} days of 2025, against Rs {{ num(sun('market_prediction', model='Last known price').mae_rs_per_mwh) }}/MWh for repeating the last known price. Adding forecast sunlight, cloud and temperature gave Rs {{ num(ps.mae_rs_per_mwh) }}/MWh, a difference whose 95% interval includes zero. Forecast sunlight helps explain price differences once I account for demand, but I find no clear improvement in price prediction or evidence for a trading strategy.

{% endif %}<!-- keep 8 lines -->

## 10. Operational risk and climate justice

In my earlier paper [1], I argued that the rules governing land, compensation and work were central to understanding who benefits from solar expansion in India (pp. 10–11). How much of that argument can I test with a national generation forecast?

Section 8 illustrates one reason I raised the question of rules. A long-term agreement can give developers greater revenue certainty (pp. 3–5), but a reduction in the loss borne by a developer tells us little about the loss borne by others unless we know the terms of the agreement. The example uses no actual contract, tariff or settlement record. I therefore cannot infer how any Indian agreement allocates this risk.

There is a further difficulty even if we know exactly how the developer and the buyer divide the loss. Drawing on published case studies, I compared Pavagada, where landowners could lease their land, with Bhadla and Fatehgarh, where people without formal title could be left out of compensation (pp. 5–8). Landless workers had nothing to lease. Neither side of the calculation in Section 8 represents pastoralists, landless workers or lessors. A smaller loss for the buyer or grid gives us no basis for concluding that any of them benefited.

The same limitation applies to the concerns I raised about water and ecology (pp. 8–9). National hourly output cannot tell us whether a better schedule reduces pressure on groundwater, grazing land or biodiversity, or identify effects on a particular park, household, caste group or aquifer. My earlier argument therefore remains untested. To assess who benefits, I would need to link plant-level output and contract terms to records of land, compensation, livelihoods and environmental conditions collected ethically with the communities concerned.

## 11. Limitations

How well these forecasts would perform in practice depends partly on what information reaches an operator in time. In this retrospective study, I assume a reporting delay of {{ cfg.reporting_lag_hours }} hours because the actual delay is undocumented.{% if wx %} Archive timestamps show when weather files were available, but I cannot tell whether an operator could have processed them by the forecast deadline.{% endif %} The blind-test readings come from a public compilation of Grid-India reports that lists no licence. They agree closely with the first dataset where the two overlap, although I did not check the original reports directly. My screening rules may also exclude genuine extremes or miss subtler errors. Without regional generation data, dated capacity figures or curtailment records, I cannot tell how much of the forecast error reflects curtailment that weather alone cannot predict.{% if wx %} The three unweighted locations provide only a rough picture of national weather. A small improvement could reflect that limited coverage, while even a large national gain might not carry over to individual plants.{% endif %} The original models had less than a year of training data and saw each season at most once. Their advantage over scaled persistence declined within about a year. I designed the timing correction, the model comparison and the simulated paths after seeing the first test results but before scoring the blind test. By then, I had already seen monthly output levels for the blind period. Finally, the scheduling exercise measures losses in weighted MW deviations and cannot establish energy losses, monetary costs or regulatory penalties.

## 12. Reproducibility

`scripts/run_pipeline.py` runs the audit, training, evaluation and figures from the checksummed workbook and one configuration file (seed {{ cfg.seed }}). `scripts/build_report.py` fills every result in this report from the saved artifacts and stops if one is missing. Full results, including intervals for other block lengths and scores by place, hour and month, are in `artifacts/tables/`, `artifacts/corrected/tables/` and `artifacts/blind/tables/`. Hourly forecasts for the test period are saved in `artifacts/test_predictions.csv`. The course paper [1] is private and is not distributed. `docs/references.md` records how each source was checked.

## Declaration

The research question, model design, experimental choices and interpretation of the results are my own. I used Anthropic’s Claude to assist with code development and OpenAI’s ChatGPT to help draft and revise the manuscript. I reviewed the entire paper, checked the citations and verified all reported results, tables and figures against the underlying data and output files. I take full responsibility for the content of this paper.

## References

1. Jain, T. (2026). *Solar expansion and climate justice in India: Who benefits, who bears the costs?* Unpublished coursework.
2. Meadows, D. (1999). *Leverage points: Places to intervene in a system.* Sustainability Institute. <https://donellameadows.org/archives/leverage-points-places-to-intervene-in-a-system/>
3. Joshi, M., & Inskeep, S. (2023). *Institutional framework of variable renewable energy forecasting in India.* National Renewable Energy Laboratory. <https://doi.org/10.2172/1985623>
4. Central Electricity Regulatory Commission (2024). *Deviation Settlement Mechanism and Related Matters Regulations, 2024.* No. L-1/260/2021/CERC. <https://cercind.gov.in/regulations/192-Noti.pdf>
5. Palchak, D., Cochran, J., Ehlen, A., McBennett, B., Milligan, M., Chernyakhovskiy, I., et al. (2017). *Greening the Grid: Pathways to integrate 175 gigawatts of renewable energy into India's electric grid, Vol. I: National study.* National Renewable Energy Laboratory. <https://doi.org/10.2172/1369138>
6. Sengupta, M., Habte, A., Wilbert, S., Gueymard, C., Remund, J., Lorenz, E., van Sark, W., & Jensen, A. R. (Eds.) (2024). *Best practices handbook for the collection and use of solar resource data for solar energy applications* (4th ed.). IEA-PVPS T16-6:2024. Sections 9.2.1 and 9.4.3.
7. Mathiesen, P., & Kleissl, J. (2011). Evaluation of numerical weather prediction for intra-day solar forecasting in the continental United States. *Solar Energy*, 85(5), 967–977. <https://doi.org/10.1016/j.solener.2011.02.013>
8. Lorenz, E., Hurka, J., Heinemann, D., & Beyer, H. G. (2009). Irradiance forecasting for the power prediction of grid-connected photovoltaic systems. *IEEE Journal of Selected Topics in Applied Earth Observations and Remote Sensing*, 2(1), 2–10. <https://doi.org/10.1109/jstars.2009.2020300> (abstract only)
9. Roy, A., Ramanan, A., Kumar, B., Abraham, C. A., Hammer, A., Barykina, E., et al. (2023). Development of a day-ahead solar power forecasting model chain for a 250 MW PV park in India. *International Journal of Energy and Environmental Engineering*, 14(4), 973–989. <https://doi.org/10.1007/s40095-023-00560-6> (abstract only)
10. Visser, L., AlSkaif, T., & van Sark, W. (2019). Benchmark analysis of day-ahead solar power forecasting techniques using weather predictions. *IEEE Photovoltaic Specialists Conference*, 2111–2116. <https://doi.org/10.1109/pvsc40753.2019.8980899> (abstract only)
11. Markovics, D., & Mayer, M. J. (2022). Comparison of machine learning methods for photovoltaic power forecasting based on numerical weather prediction. *Renewable and Sustainable Energy Reviews*, 161, 112364. <https://doi.org/10.1016/j.rser.2022.112364> (abstract only)
12. Yang, D. (2019). Standard of reference in operational day-ahead deterministic solar forecasting. *Journal of Renewable and Sustainable Energy*, 11(5), 053702. <https://doi.org/10.1063/1.5114985> (abstract only)
13. Koenker, R., & Bassett, G. (1978). Regression quantiles. *Econometrica*, 46(1), 33–50.
14. Friedman, J. H. (2001). Greedy function approximation: A gradient boosting machine. *Annals of Statistics*, 29(5), 1189–1232.
15. Gneiting, T., Balabdaoui, F., & Raftery, A. E. (2007). Probabilistic forecasts, calibration and sharpness. *Journal of the Royal Statistical Society: Series B*, 69(2), 243–268. <https://doi.org/10.1111/j.1467-9868.2007.00587.x> (abstract only)
16. Romano, Y., Patterson, E., & Candès, E. J. (2019). Conformalized quantile regression. *Advances in Neural Information Processing Systems*, 32.
17. Barber, R. F., Candès, E. J., Ramdas, A., & Tibshirani, R. J. (2023). Conformal prediction beyond exchangeability. *Annals of Statistics*, 51(2), 816–845.
18. Renkema, Y., Visser, L., & AlSkaif, T. (2024). Enhancing the reliability of probabilistic PV power forecasts using conformal prediction. *Solar Energy Advances*, 4, 100059. <https://doi.org/10.1016/j.seja.2024.100059> (abstract only)
19. Gibbs, I., & Candès, E. J. (2021). Adaptive conformal inference under distribution shift. *Advances in Neural Information Processing Systems*, 34. arXiv:2106.00170. (abstract only)
20. Kovi, V. L. S., & Perla, R. K. (2026). Probabilistic day-ahead solar power forecasting using gradient boosting-based quantile regression under practical computational constraints. SSRN preprint. <https://doi.org/10.2139/ssrn.6314965> (abstract only)
21. Mukherjee, D., Kalita, K., & Kumar, S. (2025). *Electricity demand, solar and wind generation data (September 2021–June 2025) of India at 1-hour interval* (V2). Mendeley Data. <https://doi.org/10.17632/y58jknpgs8.2>. CC BY 4.0.
22. Agrawal, P. (2026). *SolarCast-Grid: Short-term electricity demand and solar generation forecasting for grid stability.* GitHub repository, not peer reviewed. <https://github.com/PiyushAgrawal626/Short-Term-Electricity-Demand-and-Solar-Generation-Forecasting-for-Grid-Stability>
23. Künsch, H. R. (1989). The jackknife and the bootstrap for general stationary observations. *Annals of Statistics*, 17(3), 1217–1241.
24. NOAA Global Forecast System (GFS), accessed December 2026 from <https://registry.opendata.aws/noaa-gfs-bdp-pds>.
25. NASA Langley Research Center, Prediction Of Worldwide Energy Resources (POWER) Project. *Hourly all-sky surface shortwave downward irradiance* (CERES SYN1deg, 1° grid). Funded through the NASA Earth Science Division. Accessed 26 December 2026. <https://power.larc.nasa.gov/docs/methodology/data/sources_fluxes/>
26. Chernozhukov, V., Fernández-Val, I., & Galichon, A. (2010). Quantile and probability curves without crossing. *Econometrica*, 78(3), 1093–1125.
27. Ullah, M. H., Reza, S. M., Gundapaneni, L. M., Balachander, P., Babaiahgari, B., & Khan, A. A. A. (2025). *Global day-ahead electricity price dataset* (V3). Mendeley Data. <https://doi.org/10.17632/s54n4tyyz4.3>. CC BY 4.0.
28. insightLegion (2026). *India renewable power research*: 15-minute Grid-India data. GitHub, no licence stated. <https://github.com/insightLegion/india-renewable-power-research>
29. Steinwart, I., & Christmann, A. (2011). Estimating conditional quantiles with the help of the pinball loss. *Bernoulli*, 17(1), 211–225. <https://doi.org/10.3150/10-BEJ267>
30. Indian Energy Exchange. *Day-ahead market.* Accessed 28 December 2026. <https://www.iexindia.com/products/day-ahead-market>
31. Central Electricity Regulatory Commission (2023). *Indian Electricity Grid Code Regulations, 2023.* Regulation 49(1)(m)(i), p. 145. <https://cercind.gov.in/regulations/180-Regulations.pdf>
