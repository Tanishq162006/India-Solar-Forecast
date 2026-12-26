# Model experiment: rules written before running it (26 December 2026)

**Question.** Which type of model best turns recent output and forecast sunlight into tomorrow's generation?

**Status of the 2025 data.** Scores for ridge and boosted trees on 2025 were already known when this plan was written, so 2025 results here are a follow-up comparison and not a blind test. Nothing is chosen from them.

| Stage | Dates | Use |
|---|---|---|
| Train | from 16 January 2024 | fit models |
| Tune | July-October 2024, four expanding monthly folds | choose settings within each model type |
| Validate | 1 November-30 December 2024, models refitted to 30 October | choose the single winner |
| Test | 1 January-24 June 2025 | report every model, choose nothing |

**Entrants.** Simple rules (persistence, 7-day median, scaled persistence); a one-parameter sunlight rule, `7-day median x (forecast sunlight / last week's forecast sunlight)^b`; ridge; lasso; nearest neighbours (similar past days); support vector regression; random forest; extremely randomised trees; boosted trees; a small neural network (average of 5 seeds); and an equal-weight average of the learned models, fixed in advance.

**Inputs.** Past output only; plus GFS weather at 3 places; plus GFS weather at 8 places. Same rows, target scaling and hours for all.

**Fairness.** At most 8 settings per model type. Metric: daylight mean absolute error, the same as the main study. The winner is the lowest validation error, whatever happens in 2025.

**Extra check.** Every model is also refitted at the start of each test month with the same settings, as an operator would do.

**Uncertainty.** Paired 7-day block bootstrap of each model against the winner on the test period. With this many comparisons, a few intervals can exclude zero by chance.
