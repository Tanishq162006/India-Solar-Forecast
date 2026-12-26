# Future work: from a national forecast to states and single plants

These are proposals, never results. Expected benefits are drawn from other studies and may not carry over. [`extensions.csv`](extensions.csv) lists the same items in a table, and [`references.md`](references.md) records how each source was checked.

## A. A better national forecast

**Data.** Most of what is needed is public. The generation dataset used here begins in September 2021, although this study starts in 2024. The Ministry of New and Renewable Energy publishes [capacity by state](https://mnre.gov.in/static/uploads/2026/12/06c017ce83d81ddc72fcfd3dec90f0d3.pdf), and [Hunt and Bloomfield (2023)](https://zenodo.org/records/7824872) provide gridded capacity and dated totals to 2023. [ECMWF](https://ecmwf.int/en/forecasts/datasets/open-data) releases forecasts under an open licence, but its own site keeps only the latest few days; whether cloud copies reach back far enough for a test was not confirmed. Aerosol and dust forecasts are available from the [Copernicus service](https://www.ecmwf.int/node/37307).

**What changes.**

- *Weights.* On 31 October 2026, Rajasthan, Gujarat and Tamil Nadu held 56% of India's solar capacity, in proportions of about 47, 38 and 15 among themselves. The present model weights them equally. More points, weighted by dated capacity, would follow the fleet more closely.
- *A second weather model.* Blending GFS with another model targets errors they do not share.
- *Dust.* Aerosol forecasts would enter as an extra input.
- *Updating.* Calibration would adjust as outcomes arrive, in place of one winter correction.

**Evidence.** Many weather locations beat a national average in Belgium ([Berlanger et al. 2024](https://doi.org/10.1080/26941899.2024.2426786)). A blend of European and Indian models did best at one Indian park ([Roy et al. 2023](https://doi.org/10.1007/s40095-023-00560-6)). Adaptive methods maintain long-run coverage when conditions change ([Gibbs and Candès 2021](https://arxiv.org/abs/2106.00170)). Dust inputs helped at 65% of German stations in one outbreak ([Rieger et al. 2017](https://doi.org/10.5194/acp-17-13391-2017)), but gains for power can be far smaller than for sunlight ([Wang et al. 2024](https://doi.org/10.1175/waf-d-23-0203.1)).

**Fair test.** Add one change at a time, choose on past data, and score once on months not yet examined. The blind test already used 25 June 2025 to 2 November 2026, so a new test needs later data. Add the climatology–persistence reference recommended by [Yang (2019)](https://doi.org/10.1063/1.5114985).

**Main risk.** Fast growth in capacity. Older years describe a smaller fleet, and dated capacity must be the figure known at the time, not a later revision.

## B. State and regional forecasts

**Data.** This is the main obstacle. No open download of measured hourly solar generation by state was found. The Central Electricity Authority lists daily and monthly state reports, but the files tried could not be opened. A [2026 dataset](https://ieee-dataport.org/documents/indian-energy-generation-observatory-multi-source-dataset-energy-generation-power-supply) describes daily state supply and 15-minute grid observations from October 2025. NREL's interviews record the same need for a shared archive ([Joshi and Inskeep 2023](https://doi.org/10.2172/1985623)).

**What changes.** Each state would have its own weather points and its own model. State forecasts would then be reconciled so that they add up to the national figure.

**Evidence.** On a simulated Californian hierarchy, reconciliation across space and time improved forecasts at every level ([Di Fonzo and Girolimetto 2023](https://doi.org/10.1016/j.solener.2023.01.003)). In Japan, the best regional method depended on how varied the weather was ([Fonseca et al. 2015](https://doi.org/10.1002/pip.2528)).

**Fair test.** Report every state, including the worst, against its own simple rule and relative to its capacity. Compare the reconciled total with the direct national forecast on the same days.

**Main risk.** Reported state output reflects curtailment and accounting rules. State errors will also be larger, because less smoothing takes place.

## C. Single solar parks and plants

**Data.** Plant locations are public: [Ortiz et al. (2022)](https://doi.org/10.1038/s41597-022-01499-9) map 1,363 solar farms. No open hourly output for a large Indian park was found, nor open details of tilt, tracking and inverters. One listed 72 kW series from Karnataka requires a subscription, and a commenter reports that its file is missing. A data agreement with an operator would be needed.

**What changes.** The statistical conversion would give way to a physical one: forecast sunlight, then light on the tilted panel, panel temperature, inverter limits, dirt and outages. The open library [pvlib](https://doi.org/10.21105/joss.05994) covers the main steps. A statistical correction would follow. Output per 15-minute block would be required to match Indian scheduling rules.

**Evidence.** The choice of physical steps moved mean error by 13% at Hungarian plants ([Mayer and Gróf 2021](https://doi.org/10.1016/j.apenergy.2020.116239)). Roy et al. (2023) show that a working chain is feasible at a 250 MW Indian park, even with uncertain panel angles.

**Fair test.** Use only weather issued beforehand. Hold out whole plants as well as later dates, compare with the climatology–persistence reference, and separate curtailed hours from cloudy ones.

**Main risk.** One willing operator may not represent others. More accurate schedules for a park also say nothing about its effects on land or livelihoods.

## Joining the three levels

With plant or state data in hand, plant, state and national forecasts can be reconciled in one hierarchy. This comes last, since it needs data from every level.

## Ranked short list

Ordered by likely gain against effort. The ranking is a judgement.

1. More weather points, weighted by dated capacity.
2. Rolling refits with adaptive calibration. Monthly refits cut the chosen model's error by 5% in the blind test; adaptive hourly ranges are still untested.
3. The recommended climatology–persistence reference.
4. Longer history from September 2021, scaled by capacity.
5. A second weather model, blended with GFS.
6. Aerosol and dust forecasts.
7. Curtailment records used to separate lost output from cloud.
8. State forecasts, reconciled with the national total.
9. A physical forecast for one park under a data agreement.
10. Full reconciliation of plants, states and nation.
