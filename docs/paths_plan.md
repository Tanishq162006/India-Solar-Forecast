# Simulated generation paths: rules written before running (26 December 2026)

**Question.** Quantile forecasts treat each hour separately. Does a stochastic process that links errors across hours describe tomorrow's whole daylight profile better, in particular the daily average and the largest hourly ramp?

**Centre.** The model experiment's validation winner (average of eight learned models, weather at 8 places), refitted within each fold with its selected settings. All simulations except the last comparator share this centre.

**Error process.** For daylight hours 06:00-18:00, X = (actual - forecast) / usual output, where usual output is the 7-day median for that hour with a floor of 5% of the weekly level. X follows a mean-reverting Ornstein-Uhlenbeck process, dX = -theta X dt + sigma dW, observed hourly: standardised errors follow an AR(1) with coefficient phi = exp(-theta). The spread depends on the hour (root mean square error, smoothed over three hours) and log-linearly on forecast cloud cover. The process reverts to zero: no bias correction, because a correction learned in late 2024 has already been seen to fail in 2025. Output is clipped between 0 and 1.5 times the highest usable reading at that hour in the previous 7 days. 1,000 paths per day.

**Entrants.**

| Name | Hourly distribution | Link between hours |
|---|---|---|
| independent | process spread | none |
| ou | process spread | mean-reverting process |
| copula | process spread | Gaussian copula with a free correlation matrix |
| tree_copula | raw quantiles of boosted trees, 8 places | Gaussian copula with a free correlation matrix |
| ou_adaptive | as ou, spread rescaled by recent errors (exponential average, 14-day half-life, up to day T-2) | mean-reverting process |
| ou_regime | as ou, spread switches between a calm and a volatile state (two-state Markov chain over days, filtered up to T-2) | mean-reverting process |

**Data.** Parameters are fitted on out-of-sample errors from the July-October 2024 folds. Selection uses November-December 2024: lowest energy score. The regime version is kept only if it beats both ou and ou_adaptive there. For 2025, parameters are refitted on all out-of-sample 2024 errors (July-December) and nothing is chosen. Earlier 2025 scores were already known, so 2025 is a follow-up comparison.

**Scores.** Days with all 13 daylight hours usable. Energy score and variogram score (order 0.5, weights 1/hour distance) for whole paths; CRPS, 80% coverage and band width for the daily average (MW) and the largest absolute hour-to-hour change (MW); mean hourly CRPS. Paired differences against `independent` with 7-day block bootstrap intervals. Lower is better except coverage.

**Expected in advance.** Little change in hourly scores, since the hourly spreads are the same; possible gains for daily averages and ramps; no cure for poor calibration.
