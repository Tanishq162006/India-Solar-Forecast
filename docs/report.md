---
title: "From tomorrow's sunlight to tomorrow's power: day-ahead forecasting of India's national solar generation"
author: "Tanishq Jain"
date: "29 December 2026"
rights: "© 2026 Tanishq Jain. All rights reserved."
---
<!-- Rendered by scripts/build_report.py. Edit docs/report.template.md and docs/results_prose.md, not docs/report.md. -->

## Abstract

Can a weather forecast available the evening before improve on what past generation alone tells us about India's solar output? I forecast national generation for each hour of day $D+1$ at 18:00 on day $D$. I used only 2024 data to select and fit the frozen models. I evaluated the original models from 1 January 2025 to 24 June 2025, then conducted a single blind test covering 493 later days, 25 June 2025 to 2 November 2026, under rules written beforehand.

The forecast with the lowest validation error averaged eight models using weather forecasts from eight locations. In the blind test, its daylight mean absolute error (MAE) was 2,850 MW, 10.5% below scaled persistence (95% interval 4.9% to 15.7%). Adding weather to otherwise identical models cut error by 5.1% for boosted trees and 6.3% for ridge regression, roughly half the gain seen in the first test or less. Models given only past output did not clearly beat the simple rule in either test. The eight-model average lost its advantage over scaled persistence in some quarters of 2026. Refitting each month raised its overall advantage to 15.0%. Simulating whole days with linked hourly errors gave far more realistic ranges for the daily average and for sudden ramps than treating hours separately. In a hypothetical scheduling exercise, I show how a developer can bear less of the loss from a forecast error even when the total loss stays the same.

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

The target is the `Solar (MW)` column of a public workbook by Mukherjee, Kalita and Kumar [21] (CC BY 4.0), attributed by its authors to the North-Eastern Regional Load Despatch Centre, Grid-India. The study uses 12,984 hourly rows from 1 January 2024 to 24 June 2025, verified against the publisher's checksum. The dataset page states neither the time zone nor whether a reading is an instantaneous value or an hourly average. Its description also gives an end date (December 2023) that differs from its title (June 2025). After the first test, I checked which time zone and averaging convention best fit the readings. Against 15-minute Grid-India readings [28] on 2,948 daylight hours from November 2024 to June 2025, a value labelled $h$ matches the mean from $h$:00 to $h{+}1$:00 IST with a median absolute difference of 47 MW. Shifting that window by 15 or 30 minutes in either direction increased the difference more than tenfold. Results are reported in MW, and readings are not summed into energy.

Every hour has exactly one reading. However, a complete record can still include hours when the meter appears to have stopped updating. In the hours 20:00–04:00, when the sun is down across India, 111 readings exceed 1,000 MW, and the largest is 64,301 MW against a maximum of 64,701 MW for the whole series. Another 60 readings above 200 MW repeat the previous or next value exactly. The longest such run holds 64,301 MW for 48 consecutive hours from 6 March 2025, 12:00. These are treated as stale telemetry. A trailing rule also flags 135 readings above 1.5 times the previous 14-day maximum for that hour plus 1,000 MW. Some flags overlap. Together they identify 182 hours. Separately, 499 readings (3.84%) are negative, down to −69.76 MW.

The rules were set from 2024 data before any 2025 score was computed. Flagged and negative readings are not scored. In the model inputs, flagged readings are treated as missing and negatives as zero. Raw values are never altered, and Section 6 repeats the scoring with the exclusions relaxed. Of 2,275 daylight hours in the test period, 2,249 are eligible.

### 3.2 Weather forecasts

Forecasts come from the NOAA Global Forecast System (GFS) 0.25° operational archive [24]. Only the 00 UTC run of day $D$ is used, which starts 12.5 hours before the issue time. Fields are surface downward shortwave radiation, total cloud cover and 2 m temperature at 3 points (Rajasthan, Gujarat, Tamil Nadu). I use these locations as unweighted proxies for national conditions. An exploratory variant adds 5 more.

GFS radiation is an average since the start of a six-hour window, so for lead $k$ in a window starting at $b$ the hourly mean is recovered as $(k-b)A_k-(k-1-b)A_{k-1}$. The original models matched label $h$ to the hour centred on it. That was half an hour early, so a corrected set, trained under the same rules, averages the two forecast hours that each label straddles (Section 7). Of 540 target days requested, 540 passed every integrity check, and for 540 the archive's own timestamps show the files in place before the issue time. A failed day is dropped whole, by a rule fixed before scoring. 175 of 175 test days have weather.

NASA POWER hourly surface shortwave radiation at the same points [25], derived from the CERES satellite product, serves as a check on the forecasts. It is an estimate, not a ground measurement, and it is never an input to a forecast.

## 4. Problem and models

### 4.1 Timing and notation

The forecast for day $D+1$ is issued at 18:00 on day $D$. Since the publication delay is undocumented, I assume a delay of 18 hours and use only complete days. The newest usable day is therefore $D-1$, two days before the target. The code checks this for every row and stops if it fails.

Let $y_{d,h}$ be the reading on day $d$ at hour $h$, $T=D+1$ the target day, $H$ the 13 daylight hours 06:00–18:00, and $\bar y_d$ the mean of $y_{d,h}$ over $H$. The scale is the trailing 7-day daylight mean, $S_T=\tfrac17\sum_{j=2}^{8}\bar y_{T-j}$, up to missing readings. It follows growth in capacity using past data only, and is not a capacity factor.

### 4.2 Forecasting models

Three simple forecasts serve as references. With $m_{T,h}$ the median of $y_{T-2,h},\dots,y_{T-8,h}$:

$$\hat y^{\text{pers}}_{T,h}=y_{T-2,h},\qquad \hat y^{\text{med}}_{T,h}=m_{T,h},\qquad \hat y^{\text{scaled}}_{T,h}=m_{T,h}\,\bar y_{T-2}/S_T .$$

Persistence falls back on $m_{T,h}$ when the reading is flagged. The ratio $\bar y_{T-2}/S_T$ compares only hours present on both sides, and is set to 1 when fewer than 7 are usable. The baseline for skill is whichever of the three had the lowest MAE on 2024 validation folds, which was scaled persistence.

The first learned model is ridge regression. For each hour separately, with standardised predictors $x$, it solves

$$\min_{\beta_0,\beta}\ \sum_{t}\bigl(y_t/S_t-\beta_0-x_t^\top\beta\bigr)^2+\lambda\lVert\beta\rVert_2^2 .$$

The penalty $\lambda$ shrinks coefficients of correlated lags and does not apply to the intercept.

The second is gradient boosting for quantiles. For level $\tau$ the pinball loss is $\rho_\tau(u)=\max\{\tau u,(\tau-1)u\}$, whose expected value is minimised by the conditional $\tau$-quantile [13, 29]. Boosting builds $f_\tau$ as a sum of small regression trees that reduces

$$\sum_t S_t\,\rho_\tau\bigl(y_t/S_t-f_\tau(x_t)\bigr)=\sum_t\rho_\tau\bigl(y_t-S_tf_\tau(x_t)\bigr),$$

so the weights make the training loss an MW loss. The levels are 0.10, 1/5, 1/3, 0.50 and 0.90. The median serves as the point forecast.

Both families receive the same lag inputs: readings 2, 3, 4, 7, 8 days before the target, trailing means over 3, 7, 14 days, 7-day median and range, recent daily levels, and solar elevation. Day of year is left out, because one training year is too little to learn a seasonal cycle. Trees also receive the hour. Weather versions add the forecast fields and their departure from earlier forecasts at the same lead. Rows, tuning grids and targets are identical, so the difference between paired models is the weather input. The models cover hours 5 to 19. For other hours I use $m_{T,h}$. Forecasts are clipped at zero.

### 4.3 Calibrating the ranges

Separately fitted quantiles can cross, so I sort them within each hour, following the idea of rearrangement in Chernozhukov et al. [26]. Residuals $r_i=(y_i-\hat q_{\tau,i})/w_i$ are then computed on 1 November 2024 to 30 December 2024, with $w=\max(m,0.05\,S)$, and $\delta_\tau$ is the $\lceil(n+1)\tau\rceil$-th smallest of the $n=767$ residuals. The calibrated quantile is $\hat q_\tau+w\,\delta_\tau$, sorted again. This one-sided shift per level is related to, but not the same as, the interval method in [16]. The coverage guarantee in [16] assumes exchangeable data. I would question that assumption here. Hourly solar output is autocorrelated and seasonal, yet I apply winter residuals to spring and summer. I therefore measure the coverage of the adjusted quantiles directly (see also [17]).

## 5. Validation design

I chose the hyperparameters and baseline by expanding-window validation on July to October 2024, leaving out the day before each fold. The chosen models were refitted on 16 January 2024 to 30 October 2024 and calibrated as above. Models, configuration and code were then hashed (model file `50ad5f4dcd1b`) before the test period was scored. A first scoring attempt stopped on an internal check before showing any score. It exposed a bug in how a day without readings was handled. The bug was fixed for all dates, and the models were retrained on 2024 data and frozen again (`docs/decisions.md`, item 8).

On the 2024 folds the simple rules had an MAE of 2,412 MW (persistence), 2,560 MW (7-day median) and 2,408 MW (scaled persistence). Weather lowered the error of ridge from 2,398 to 2,205 MW and that of boosted trees from 2,370 to 2,174 MW. The selected settings are in `artifacts/freeze.json`.

The primary measure is MAE over eligible daylight hours, with skill $1-\text{MAE}/\text{MAE}_{\text{baseline}}$. Bias is forecast minus actual, and ramp MAE is the error in hour-to-hour changes. Hours within a day are dependent, so models are compared with a moving-block bootstrap [23] on whole days: 5,000 resamples of 7-day blocks, using the same days for both models and percentile intervals. Blocks of 3 and 14 days are a check. The intervals describe sampling variation within this one test period, not other years.

`docs/decisions.md` logs the design changes made during development. I judged these changes on the same 2024 folds, which makes the validation errors somewhat optimistic. None of these decisions used the test period.

## 6. Results

### 6.1 First test: does forecast sunlight help?

I first report the models as I froze them before seeing any 2025 scores, including the original timing of the weather inputs.

**Table 1.** Test-period daylight errors in MW, 2,249 hours on 174 days with scorable readings and weather data. All models use the same rows.

| Model                             | MAE   | RMSE  | Bias | Ramp MAE | Skill     |
|:----------------------------------|------:|------:|-----:|---------:|----------:|
| Persistence                       | 2,313 | 3,599 | −36  | 1,328    | −1.5%     |
| 7-day median                      | 2,655 | 4,081 | +175 | 1,273    | −16.6%    |
| Scaled persistence                | 2,278 | 3,495 | +233 | 1,240    | reference |
| Ridge, lags only                  | 2,371 | 3,518 | −176 | 1,214    | −4.1%     |
| Ridge + weather                   | 1,989 | 2,915 | −109 | 1,168    | 12.7%     |
| Boosted trees, lags only          | 2,388 | 3,630 | −37  | 1,512    | −4.8%     |
| Boosted trees + weather           | 2,134 | 3,202 | +187 | 1,385    | 6.3%      |
| Boosted trees + weather, 8 points | 2,064 | 3,139 | +227 | 1,385    | 9.4%      |

Weather data were available for all 175 test days, although 1 had no usable daylight readings.

<!-- interpretation of the main results: docs/results_prose.md -->

When I held the rows, targets and tuning fixed, adding GFS forecasts reduced daylight MAE by 254 MW (10.6%; 95% interval 109 to 416 MW) for boosted trees and by 381 MW (16.1%; 207 to 637 MW) for ridge. Both intervals exclude zero at every block length tried. Errors are largest in June and January.

![Daylight MAE by hour of day and by month of the test period.](../artifacts/figures/mae_hour_month.png)

How much of this improvement could I have obtained simply by fitting a more complicated model to past output? Lag-only trees had a higher MAE than scaled persistence. Subtracting their MAE from the baseline MAE gives −110 MW, with an interval from −229 to +86 MW. Since this interval includes zero, I cannot conclude that the trees performed worse. I also see little evidence that changing the algorithm alone improved the forecast.

The evidence for an improvement over the baseline is weaker than for an improvement over the same model without weather. Boosted trees with weather performed best among the three-site models in validation. Their test skill was 6.3%, but the interval includes zero with 3-day blocks (−1.1% to 14.7%), and a Diebold–Mariano test with autocorrelation-robust errors gives p = 0.16. Ridge with weather had higher test skill at 12.7% (3.8% to 23.7%; p = 0.03). However, the interval for the difference in MAE between the two weather models runs from −317 to +45 MW. Choosing ridge on the strength of its lower error here would mean using the test set to select the model.

Judging calibration by coverage alone would give a misleading impression. The adjustment based on November and December raised coverage of the nominal 80% interval from 71.3% to 84.2%, but widened the intervals from 5,864 to 8,712 MW and raised mean pinball loss from 798 to 925 MW. The late-2024 bias did not persist, so the correction pushed the lower and middle quantiles too low. This is why I question whether the winter residuals and those from the test period can be treated as exchangeable (Section 4.3).

![Reliability of the quantile forecasts: nominal level against the observed share of readings at or below the forecast.](../artifacts/figures/reliability.png)

When I included the flagged readings, errors rose for all models, as one might expect when a meter repeats the same reading for hours. The ranking of scaled persistence, lag-only trees and trees with weather remained unchanged.


### 6.2 From sunlight to generation

I added this analysis and the next after seeing the 2025 scores. Both use the corrected timing explained in Section 7 and leave the original frozen models unchanged.


If GFS helped predict generation, how well did it predict sunlight itself? Averaged over the three points, GFS sunlight in 2025 was 35 W/m² too high against the satellite estimate, and its hourly MAE (44 W/m²) was larger than that of simply repeating the value from two days earlier (32 W/m²). The generation models also use changes in sunlight relative to the previous week. When I compared these daily changes, the correlation between GFS and the satellite estimate was 0.74, against 0.63 for persistence. A model can learn to correct a persistent bias. It would have more difficulty accounting for a change in sunlight that the forecast missed altogether.

These changes were also associated with changes in national output. Daily generation relative to the previous week had a correlation of 0.65 with forecast sunlight on the same scale (0.52 to 0.79, 172 days), although the sunlight comes from only three points.


To estimate how much a better sunlight forecast might help, I gave the frozen models the satellite estimate for the target day itself. This information would be unavailable at the time of forecasting. The error of ridge falls from 2,369 MW with past output only to 1,973 MW with the real forecast and 1,546 MW with the satellite estimate. By this comparison, the actual forecast delivers 48.1% of the improvement obtained with the satellite estimate. The satellite values are estimates with errors of their own, so exact sunlight might help more. The remaining 1,546 MW of error could reflect conditions in other regions, curtailment, plant availability, dust, measurement errors or limitations of the model itself.

### 6.3 Which kind of model works best?

The experiment followed rules written before it was run (`docs/experiment_plan.md`). Each of 8 model types, with at most eight settings, was tuned on July to October 2024, refitted, and compared on 767 daylight hours from November and December 2024. I selected the model with the lowest validation error. Since I already knew how the first models performed in 2025, I treat the 2025 column as a follow-up comparison.

**Table 2.** Model experiment, daylight MAE in MW. Validation: 767 hours, November-December 2024. 2025: 2,249 hours. Sorted by validation error with eight weather places.

| Model                                    | 2024: output only | 3 places | 8 places | 2025: output only | 3 places | 8 places |
|:-----------------------------------------|------------------:|---------:|---------:|------------------:|---------:|---------:|
| Average of all learned models            | 2,402             | 2,230    | 1,947    | 2,362             | 2,018    | 1,963    |
| Sunlight rule (1 parameter)              | -                 | 2,265    | 1,965    | -                 | 2,328    | 2,260    |
| Support vector regression                | 2,475             | 2,351    | 2,022    | 2,315             | 2,040    | 2,046    |
| Neural network                           | 2,433             | 2,312    | 2,037    | 2,496             | 2,040    | 2,035    |
| Random forest                            | 2,493             | 2,285    | 2,038    | 2,392             | 2,070    | 2,023    |
| Boosted trees                            | 2,516             | 2,316    | 2,075    | 2,384             | 2,149    | 2,063    |
| Ridge regression                         | 2,467             | 2,337    | 2,115    | 2,369             | 1,973    | 1,939    |
| Lasso regression                         | 2,500             | 2,454    | 2,124    | 2,390             | 2,000    | 1,929    |
| Extremely randomised trees               | 2,512             | 2,332    | 2,126    | 2,430             | 2,117    | 2,053    |
| Similar past days (nearest neighbours)   | 2,600             | 2,543    | 2,624    | 2,833             | 2,700    | 2,761    |
| Scaled persistence (no inputs to choose) | 2,395             | -        | -        | 2,278             | -        | -        |

The average of all learned models with weather at eight places had the lowest validation MAE. Its MAE was 1,963 MW in 2025, 13.8% below the baseline. It ranked 3 of 32 in 2025. The leader, lasso regression with weather at eight places, was 34 MW lower, a gap whose interval includes zero. Of the 8 other learned models with weather at eight places, 6 were statistically indistinguishable from the validation winner. Without weather, no learned model beat the baseline in 2025. I therefore see stronger evidence for the value of the inputs than for preferring any one algorithm.

Moving from three to eight weather points lowered the 2025 error of the average by 55 MW, and refitting each month lowered it to 1,888 MW. Some selected settings lie at the edge of their grids, so further tuning could shift individual entries, and with 31 comparisons a few intervals may exclude zero by chance.


![Validation error (2024) against 2025 error for every model and input set, corrected timing.](../artifacts/corrected/figures/experiment.png)

### 6.4 Do simulated paths describe the whole day better?

Hourly quantiles say nothing about how errors at 10:00 and 11:00 move together, yet the daily average and sudden ramps depend on it. Following rules written beforehand (`docs/paths_plan.md`), the relative error $X_t$ of the winning forecast was modelled as a mean-reverting Ornstein–Uhlenbeck process, $dX_t=-\theta X_t\,dt+\sigma\,dW_t$, with a spread that varies by hour and forecast cloud. 1,000 daylight paths were drawn for each day. The parameters come from out-of-sample 2024 errors, and the entry was chosen by energy score on November and December 2024.

**Table 3.** Simulated daylight paths. Energy score on 52 days of November-December 2024 (used to choose), then results on 172 days of 2025. Lower scores are better; coverage (cov.) should be near 80%. Mean = daylight average; ramp = largest hour-to-hour change.

| Simulation                          | Energy 2024 | Energy 2025 | Variogram | Mean CRPS | Mean cov. | Ramp CRPS | Ramp cov. |
|:------------------------------------|------------:|------------:|----------:|----------:|----------:|----------:|----------:|
| Hours drawn independently           | 6,843       | 7,280       | 239       | 1,265     | 56.4%     | 3,194     | 32.6%     |
| Mean-reverting process              | 6,619       | 6,968       | 142       | 1,241     | 86.6%     | 1,230     | 75.0%     |
| Gaussian copula, same spreads       | 6,578       | 6,891       | 127       | 1,282     | 90.1%     | 1,098     | 84.3%     |
| Gaussian copula, boosted trees      | 6,711       | 6,701       | 143       | 1,215     | 69.8%     | 1,153     | 76.7%     |
| Mean-reverting, recent-error spread | 6,324       | 6,713       | 135       | 1,202     | 83.7%     | 1,113     | 74.4%     |
| Mean-reverting, two regimes         | 6,514       | 6,697       | 135       | 1,208     | 81.4%     | 1,105     | 75.6%     |


On average, half of a forecast deviation fades in about 3 hours. The validation winner lets the spread follow recent forecast errors, using only errors known at the issue time. On 172 complete days of 2025 it lowered the energy score by 7.8% against drawing each hour separately, and the continuous ranked probability score (CRPS) of the largest hourly change by 65.1%. For the daily average the 2025 gain of 5.0% is uncertain (its interval includes zero), but the 80% interval covered 83.7% of outcomes, against 56.4% for independent hours. Coverage of the largest hourly change rose from 32.6% to 74.4%, still short of 80%.

Drawing hours independently exaggerates swings in output. I would therefore interpret the improvement for ramps as a measure of what we lose by ignoring the relationship between hours. It tells us little about how this method compares with best practice. A Gaussian copula performed similarly on most measures, suggesting that linking hours and updating the spread mattered more than the particular process I chose. A version that switches between calm and volatile regimes did not beat the adaptive version in validation and was not kept.

## 7. Blind test on unseen data

### 7.1 Design

Since I knew the first test scores when I designed Sections 6.2 to 6.4, I needed a separate period to assess whether the results held up. The period from 25 June 2025 to 2 November 2026 had not been used for any forecast, choice or score. I specified the rules, systems and comparisons in advance (`docs/blind_test_plan.md`), hashed the models and code, and scored the period once.

The first models matched weather half an hour early (Section 3). A corrected set was trained on 2024 data with the same grids, splits and rules. On the first test the change was small: ridge with weather moved from 1,989 to 1,973 MW and boosted trees from 2,134 to 2,149 MW. Both sets were scored here.

I estimated hourly output from a public compilation of 15-minute Grid-India readings [28] and screened it by rules fixed beforehand. All 496 weather runs were complete and published before the issue time. Of 6,448 daylight hours, 6,380 were scored. The rest had unusable or negative readings. Mean output was 39,844 MW, against 34,347 MW in the first test, which helps explain why absolute errors in MW were larger in the blind test.

<!-- keep 12 lines -->

### 7.2 Results

**Table 4.** Blind test, 6,380 daylight hours on 493 days. Errors in MW. The last three columns use corrected timing; skill is against scaled persistence, with 95% block-bootstrap intervals for the comparisons named in advance.

| System                                      | Original MAE | Corrected MAE | Bias | Skill                 | MAE / mean output |
|:--------------------------------------------|-------------:|--------------:|-----:|----------------------:|------------------:|
| Scaled persistence (simple rule)            | 3,185        | 3,185         | +200 | reference             | 8.0%              |
| Persistence                                 | 3,201        | 3,201         | −88  | −0.5%                 | 8.0%              |
| 7-day median                                | 3,355        | 3,355         | +103 | −5.3%                 | 8.4%              |
| Ridge, past output only                     | 3,136        | 3,137         | −119 | 1.5% (−3.9% to 6.1%)  | 7.9%              |
| Boosted trees, past output only             | 3,131        | 3,128         | +71  | 1.8% (−2.5% to 5.5%)  | 7.9%              |
| Ridge + weather, 3 places                   | 3,011        | 2,941         | −332 | 7.7% (2.5% to 12.5%)  | 7.4%              |
| Boosted trees + weather, 3 places           | 2,960        | 2,970         | −30  | 6.8% (1.9% to 11.2%)  | 7.5%              |
| Boosted trees + weather, 8 places           | 3,028        | 3,110         | +328 | 2.3% (−4.4% to 8.6%)  | 7.8%              |
| Average of eight models + weather, 8 places | 2,846        | 2,850         | −89  | 10.5% (4.9% to 15.7%) | 7.2%              |
| The same, refitted monthly (secondary)      | -            | 2,706         | −77  | 15.0%                 | 6.8%              |


Adding weather again reduced error for both model types, although by less than in the first test. For these paired comparisons, all intervals based on 7-day blocks excluded zero, only narrowly in the case of ridge with the original timing. With corrected timing, adding weather cut 159 MW from boosted trees (95% interval 40 to 284) and 197 MW from ridge (88 to 320). That is 5.1% and 6.3%, against 9.9% and 16.7% in the first test. Lag-only models again could not be separated from scaled persistence.

I selected the eight-model average using 2024 data. It ranked third of 32 systems in the first test. In the blind test it had the lowest error of all systems fitted once, 10.5% below scaled persistence. The original-timing version did equally well (10.6%). I would hesitate to attribute this result to the number of locations. Extending coverage from three to eight locations helped boosted trees in validation but failed to do so in the blind test. Correcting the timing helped ridge, increased error for the eight-location trees and made no clear difference to the other two weather forecasts.

The overall result also conceals how much the advantage of the eight-model average declined over time. Its skill was 19.2% in the third quarter of 2025 but −5.1% in the second quarter of 2026 and −8.6% from 1 October to 2 November 2026. Refitting at the start of each month, a secondary analysis named in advance, cut error by a further 5.0% (3.0% to 7.0%) and kept skill positive in every quarter. Output was higher in this period than in the first test, which is consistent with growing capacity. That may help explain why the original models lost accuracy relative to scaled persistence, although I did not test that explanation.

![Blind test: error relative to the simple rule by quarter, for the same model fitted once on 2024 data or refitted each month. Hollow points mark partial quarters.](../artifacts/figures/blind_quarters.png)

During the monsoon, from June to September, the MAE of the eight-model average was 8.4% of mean output, against 6.2% in other months. Even in these harder months, its error was 12.6% below that of scaled persistence.


The one-off calibration again widened the hourly bands and raised pinball loss (1,099 to 1,175 MW), while coverage rose from 73.4% to 82.1%. The 80% intervals from simulated paths covered 78.5% of daily averages and 78.1% of largest hourly changes on 474 complete days, against 45.4% and 44.5% when hours were drawn separately.

## 8. Scheduling under unequal costs

Suppose a schedule $s$ is fixed before output $Y$ is known, with loss

$$L(s,Y)=c_s\max(s-Y,0)+c_e\max(Y-s,0).$$

The first term is a shortfall, where less is delivered than scheduled, and the second an excess. If $Y$ has a continuous distribution function $F$, then $\tfrac{d}{ds}\mathbb E\,L=c_sF(s)-c_e\{1-F(s)\}$, which is zero at $F(s^*)=c_e/(c_s+c_e)$. The best schedule is that quantile of the forecast distribution. When shortfall costs 1, 2 or 4 times as much as excess, the levels are 1/2, 1/3 and 1/5, so a costlier shortfall calls for a lower schedule. The ratios are illustrative and do not come from any tariff or regulation.

**Table 5.** Mean hypothetical loss per daylight hour in weighted MW (2,249 hours). Ratios are shortfall to excess cost. The last column is the reduction against the baseline with a 95% block-bootstrap interval; negative values mean a larger loss. At 1:1 the median is the optimal quantile.

| Ratio | Schedule                                   | Loss  | Shortfall | Excess | Reduction                 |
|:------|:-------------------------------------------|------:|----------:|-------:|--------------------------:|
| 1:1   | Scaled persistence (baseline)              | 2,278 | 1,255     | 1,022  | reference                 |
| 1:1   | Boosted trees, lags only: median           | 2,843 | 762       | 2,080  | −24.8% (−38.9% to −10.8%) |
| 1:1   | Boosted trees + weather: median            | 2,559 | 659       | 1,900  | −12.3% (−25.8% to 1.8%)   |
| 2:1   | Scaled persistence (baseline)              | 3,533 | 2,511     | 1,022  | reference                 |
| 2:1   | Boosted trees, lags only: median           | 3,605 | 1,525     | 2,080  | −2.0% (−10.8% to 8.0%)    |
| 2:1   | Boosted trees, lags only: optimal quantile | 4,234 | 809       | 3,425  | −19.8% (−41.2% to −3.5%)  |
| 2:1   | Boosted trees + weather: median            | 3,218 | 1,318     | 1,900  | 8.9% (0.4% to 18.9%)      |
| 2:1   | Boosted trees + weather: optimal quantile  | 3,711 | 711       | 3,000  | −5.0% (−23.5% to 10.3%)   |
| 4:1   | Scaled persistence (baseline)              | 6,044 | 5,022     | 1,022  | reference                 |
| 4:1   | Boosted trees, lags only: median           | 5,129 | 3,049     | 2,080  | 15.1% (5.4% to 26.4%)     |
| 4:1   | Boosted trees, lags only: optimal quantile | 5,772 | 948       | 4,824  | 4.5% (−17.2% to 19.2%)    |
| 4:1   | Boosted trees + weather: median            | 4,536 | 2,636     | 1,900  | 25.0% (15.8% to 35.4%)    |
| 4:1   | Boosted trees + weather: optimal quantile  | 4,999 | 726       | 4,273  | 17.3% (−2.3% to 31.5%)    |

At both unequal cost ratios, scheduling at the prescribed calibrated quantile led to a larger loss than scheduling at the calibrated median. The formula identifies which quantile to use, but how well can we estimate it? The winter adjustment had pushed the lower quantiles too low. As a diagnostic added after seeing the scores, the uncalibrated quantile cuts the 4:1 loss by 30.4% against the baseline (22.8% to 37.9%). I suspect the problem lies in calibration, but this explanation needs to be tested on new data.

Who bears the loss is a separate question. Let a developer carry shares $\alpha_s,\alpha_e\in[0,1]$ of the shortfall loss $L_s$ and excess loss $L_e$, and the buyer or grid carry the rest:

$$\underbrace{\alpha_sL_s+\alpha_eL_e}_{\text{developer}}+\underbrace{(1-\alpha_s)L_s+(1-\alpha_e)L_e}_{\text{buyer/grid}}=L_s+L_e .$$

A better forecast can change the schedule and hence the total loss. Once the schedule and output are fixed, however, the total is independent of $\alpha$.

As an example, take the 2:1 schedule set at the calibrated quantile of boosted trees with weather. Its loss is 3,711 weighted MW per daylight hour. A developer who carries all of it bears 3,711, one who shares it equally bears 1,856, and one who carries only the shortfall bears 711. In each case, whatever the developer saves, the buyer or grid assumes. Counting the developer's saving as a gain for the system would overlook who now bears that loss.

## 9. Link to the electricity price

Does a forecast that helps predict generation also help predict the price of electricity? The Indian Energy Exchange (IEX) runs a day-ahead auction for electricity delivered the next day [30]. I use the IEX prices compiled by Ullah et al. [27]. The analysis follows rules written beforehand (`docs/market_plan.md`) and covers delivery days to 31 May 2025. The weather run used here was complete by 10:00 IST on all 540 days checked, before day-ahead bidding closes at 11:00 [31]. A bidder could have used those files, but the generation forecast I issue at 18:00 would have arrived too late. `docs/market_link.md` compares other instruments, including electricity futures and exchange shares.


From January to May 2025 the average price was Rs 2,207/MWh for the hour from 13:00 and Rs 8,237/MWh for the hour from 19:00. This pattern is consistent with solar supply lowering midday prices, though demand also varies over the day.

The relationship is harder to see when I compare one day with another. Relative to the week before, forecast sunlight and the solar-hour price are almost uncorrelated (0.02; −0.12 to 0.14). With demand, wind and weekends held fixed, 10% more sunlight goes with a price about 3.2% lower (0.7% to 5.6%). I find no comparable association in the evening (+0.07; −0.17 to +0.32). Demand matters far more, with a coefficient of 3.8. I would be cautious about drawing a causal conclusion from this association. There is also a practical limitation. The adjustment uses recorded demand, which bidders do not know in advance.

To see what a bidder could have predicted, I first used past prices alone. This model had an MAE of Rs 240/MWh on 151 days of 2025, against Rs 338/MWh for repeating the last known price. Adding forecast sunlight, cloud and temperature gave Rs 246/MWh, a difference whose 95% interval includes zero. Forecast sunlight helps explain price differences once I account for demand, but I find no clear improvement in price prediction or evidence for a trading strategy.

<!-- keep 8 lines -->

## 10. Operational risk and climate justice

In my earlier paper [1], I argued that the rules governing land, compensation and work were central to understanding who benefits from solar expansion in India (pp. 10–11). How much of that argument can I test with a national generation forecast?

Section 8 illustrates one reason I raised the question of rules. A long-term agreement can give developers greater revenue certainty (pp. 3–5), but a reduction in the loss borne by a developer tells us little about the loss borne by others unless we know the terms of the agreement. The example uses no actual contract, tariff or settlement record. I therefore cannot infer how any Indian agreement allocates this risk.

There is a further difficulty even if we know exactly how the developer and the buyer divide the loss. Drawing on published case studies, I compared Pavagada, where landowners could lease their land, with Bhadla and Fatehgarh, where people without formal title could be left out of compensation (pp. 5–8). Landless workers had nothing to lease. Neither side of the calculation in Section 8 represents pastoralists, landless workers or lessors. A smaller loss for the buyer or grid gives us no basis for concluding that any of them benefited.

The same limitation applies to the concerns I raised about water and ecology (pp. 8–9). National hourly output cannot tell us whether a better schedule reduces pressure on groundwater, grazing land or biodiversity, or identify effects on a particular park, household, caste group or aquifer. My earlier argument therefore remains untested. To assess who benefits, I would need to link plant-level output and contract terms to records of land, compensation, livelihoods and environmental conditions collected ethically with the communities concerned.

## 11. Limitations

How well these forecasts would perform in practice depends partly on what information reaches an operator in time. In this retrospective study, I assume a reporting delay of 18 hours because the actual delay is undocumented. Archive timestamps show when weather files were available, but I cannot tell whether an operator could have processed them by the forecast deadline. The blind-test readings come from a public compilation of Grid-India reports that lists no licence. They agree closely with the first dataset where the two overlap, although I did not check the original reports directly. My screening rules may also exclude genuine extremes or miss subtler errors. Without regional generation data, dated capacity figures or curtailment records, I cannot tell how much of the forecast error reflects curtailment that weather alone cannot predict. The three unweighted locations provide only a rough picture of national weather. A small improvement could reflect that limited coverage, while even a large national gain might not carry over to individual plants. The original models had less than a year of training data and saw each season at most once. Their advantage over scaled persistence declined within about a year. I designed the timing correction, the model comparison and the simulated paths after seeing the first test results but before scoring the blind test. By then, I had already seen monthly output levels for the blind period. Finally, the scheduling exercise measures losses in weighted MW deviations and cannot establish energy losses, monetary costs or regulatory penalties.

## 12. Reproducibility

`scripts/run_pipeline.py` runs the audit, training, evaluation and figures from the checksummed workbook and one configuration file (seed 20261226). `scripts/build_report.py` fills every result in this report from the saved artifacts and stops if one is missing. Full results, including intervals for other block lengths and scores by place, hour and month, are in `artifacts/tables/`, `artifacts/corrected/tables/` and `artifacts/blind/tables/`. Hourly forecasts for the test period are saved in `artifacts/test_predictions.csv`. The course paper [1] is private and is not distributed. `docs/references.md` records how each source was checked.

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
