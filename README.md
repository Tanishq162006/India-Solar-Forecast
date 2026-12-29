# India Solar Forecast

<!-- Rendered by scripts/build_report.py. Edit README.template.md, not README.md. -->

Day-ahead forecasts of India's national solar generation, hour by hour, as a historical replay. The project asks whether weather forecasts that were already published at the issue time improve on the same model given only past generation. It also measures forecast uncertainty and applies the forecasts to a hypothetical scheduling problem.

## Quick start

```bash
.venv/bin/python -m streamlit run app.py
```

The dashboard opens in a browser and reads the saved artifacts, so it needs no network, account or key.

## Results

The work follows one chain: forecast tomorrow's sunlight, convert it into expected generation, and measure how far the result can be trusted.


### Blind test

The models were chosen on 2024 data and scored once on 493 unseen days, 25 June 2025 to 2 November 2026, under rules written beforehand ([docs/blind_test_plan.md](docs/blind_test_plan.md)). The selected model's error was 10.5% below a simple rule (95% interval 4.9% to 15.7%). Its advantage faded during 2026 unless it was refitted each month.

**Table 1.** Blind test, 6,380 daylight hours on 493 days. Errors in MW. The last three columns use corrected timing; skill is against scaled persistence, with 95% block-bootstrap intervals for the comparisons named in advance.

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

### First test

Forecasts are issued at 18:00 for the next day (IST). The models were frozen on 2024 data and scored on 1 January 2025 to 24 June 2025. The baseline, chosen on 2024 data, is: Scaled persistence.

**Table 2.** Test-period daylight errors in MW, 2,249 hours on 174 days with scorable readings and weather data. All models use the same rows.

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

**Table 3.** Paired differences in daylight MAE, in MW, with 95% bootstrap intervals for three block lengths. Positive values favour B. "Common" rows are days with weather data.

| Comparison (A vs B)                                 | Rows   | A − B | 7-day blocks | 3-day blocks | 14-day blocks |
|:----------------------------------------------------|:-------|------:|-------------:|-------------:|--------------:|
| Boosted trees, lags only vs Boosted trees + weather | common | +254  | +109 to +416 | +122 to +394 | +93 to +445   |
| Ridge, lags only vs Ridge + weather                 | common | +381  | +207 to +637 | +200 to +624 | +207 to +614  |
| Scaled persistence vs Ridge + weather               | common | +288  | +80 to +589  | +65 to +546  | +91 to +569   |
| Scaled persistence vs Boosted trees + weather       | common | +144  | +11 to +387  | −22 to +349  | +28 to +426   |
| Scaled persistence vs Ridge, lags only              | all    | −93   | −277 to +103 | −304 to +119 | −260 to +103  |
| Scaled persistence vs Boosted trees, lags only      | all    | −110  | −229 to +86  | −279 to +85  | −200 to +88   |

**Table 4.** Quantile forecasts on 2,249 daylight hours. Pinball loss is averaged over the five levels; the 10–90% interval is nominally 80%. Pinball and width are in MW. Crossings are counted before sorting.

| Model                    | Calibrated | Pinball | Coverage | Width  | Hours with crossing |
|:-------------------------|-----------:|--------:|---------:|-------:|--------------------:|
| Boosted trees, lags only | no         | 905     | 77.3%    | 7,538  | 446                 |
| Boosted trees, lags only | yes        | 1,054   | 85.5%    | 10,114 | 446                 |
| Boosted trees + weather  | no         | 798     | 71.3%    | 5,864  | 791                 |
| Boosted trees + weather  | yes        | 925     | 84.2%    | 8,712  | 791                 |

![Observed output, forecasts and 80% band for one week of the test period](artifacts/figures/example_week.png)

### Model experiment

8 types of learned model were tuned and compared on 2024 data under rules fixed in advance ([docs/experiment_plan.md](docs/experiment_plan.md)). The 2025 column is a follow-up comparison, because earlier 2025 scores were already known.

**Table 5.** Model experiment, daylight MAE in MW. Validation: 767 hours, November-December 2024. 2025: 2,249 hours. Sorted by validation error with eight weather places.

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

The full report is in [docs/report.md](docs/report.md) and [docs/report.pdf](docs/report.pdf).

## Setup

The repository expects Python 3.11 in `.venv`. To recreate it with [uv](https://docs.astral.sh/uv/), whose global cache avoids repeated downloads:

```bash
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

The PDF report also needs `pandoc` and `tectonic` on the path.

## Full pipeline

```bash
# 1. Weather (optional; downloads selected byte ranges from the public NOAA archive)
.venv/bin/python scripts/fetch_weather.py gate      # one known field and one full day
.venv/bin/python scripts/fetch_weather.py sample    # ten development dates
.venv/bin/python scripts/fetch_weather.py full
.venv/bin/python scripts/fetch_weather.py build

# 2. Experiment: all steps, or name the ones to run
.venv/bin/python scripts/run_pipeline.py
.venv/bin/python scripts/run_pipeline.py audit train evaluate posthoc sunlight experiment figures

# Same study with corrected hour labels, then the later analyses
ISF_VARIANT=corrected .venv/bin/python scripts/run_pipeline.py

# Blind test: weather, then one scoring (refuses to run twice). Needs data/raw/blind/grid_india_15min.csv, which is not distributed
.venv/bin/python scripts/fetch_blind_weather.py
PYTHONPATH=src .venv/bin/python -c "from isf import blind; blind.run()"

# 3. Report and README, filled from the artifacts
.venv/bin/python scripts/build_report.py

# Tests
.venv/bin/python -m pytest
```

Without step 1, the pipeline still trains and evaluates the lag-only models. `train` uses data before 1 January 2025 only and writes `artifacts/freeze.json`; `evaluate` refuses to run if the configuration or models have changed since.

## Layout

| Path | Contents |
|---|---|
| `config/experiment.yaml` | Issue time, splits, eligibility rules, features, seed |
| `src/isf/` | Ingestion and audit, weather, features, models, evaluation, scheduling |
| `scripts/` | Command-line entry points |
| `app.py`, `app_lib/` | Streamlit dashboard |
| `artifacts/` | Frozen models, hourly test forecasts, tables, figures |
| `data/raw/` | Original workbook with checksum, and data-gate evidence |
| `docs/` | Report, references, plans, data dictionary |
| `tests/` | Tests for parsing, leakage, metrics, bootstrap and scheduling |

## Limitations

- The source does not document its publication delay; the replay assumes 18 hours. A label h means the average from h:00 to h+1:00 IST, established by comparison with 15-minute Grid-India readings.
- Accuracy is in MW. Readings are not summed into energy, and scheduling losses are weighted MW deviations, not money.
- The workbook contains impossible night-time readings and stuck telemetry. 182 of 12,984 hours are flagged and not scored; raw values are kept.
- The models were fitted on less than one year of data and lose accuracy as they age.
- Interval coverage is measured, not guaranteed, because the data are dependent over time.
- Weather comes from 3 unweighted points, not a capacity-weighted national measure.
- This is a replay of past dates, not a live service. National data cannot show effects on any solar park, household or community.

## Data, licences and citations

The code is released under the [MIT License](LICENSE). The licence does not cover the paper or the data.

**Paper:** © 2026 Tanishq Jain. All rights reserved. This applies to `docs/report.pdf`, its source text and its figures. Details are in [NOTICE.md](NOTICE.md), and [CITATION.cff](CITATION.cff) gives the citation.

The data keeps the terms of its sources:

- **Generation:** Mukherjee, D., Kalita, K., & Kumar, S. (2025). *Electricity Demand, Solar and Wind Generation Data (September 2021–June 2025) of India at 1-hour interval* (V2). Mendeley Data. <https://doi.org/10.17632/y58jknpgs8.2>. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The workbook is unmodified; flags and derived tables were added by this project.
- **Blind-test readings:** 15-minute national solar output compiled from Grid-India daily reports by <https://github.com/insightLegion/india-renewable-power-research>. No licence is stated, so the file and the hourly forecasts paired with its readings (`artifacts/blind/predictions.parquet`) are excluded from Git; its checksum is in `docs/blind_test_plan.md`.
- **Electricity prices:** Ullah et al. (2025), <https://doi.org/10.17632/s54n4tyyz4.3>, CC BY 4.0, and monthly reports of the Central Electricity Regulatory Commission. Block prices originate from IEX and are excluded from Git; `scripts/fetch_prices.py` rebuilds them.
- **Weather:** NOAA Global Forecast System (GFS), accessed December 2026 from <https://registry.opendata.aws/noaa-gfs-bdp-pds>. Open data, attribution requested. The files here are extracted and transformed values, not original NOAA data, and NOAA does not endorse this project.
- **Satellite sunlight:** hourly surface shortwave radiation from the NASA POWER project (<https://power.larc.nasa.gov>), accessed December 2026. Used as a check, never as a forecast input.
- **Development fixture:** `data/raw/weather_sample.json` comes from the [Open-Meteo Single Runs API](https://open-meteo.com/en/docs/single-runs-api) (ECMWF IFS). It may be a retrospective hindcast and is not used in any result. Weather data by Open-Meteo.com, [CC BY 4.0](https://open-meteo.com/en/licence).
- **Related paper:** Jain, T. (2026), unpublished coursework, not distributed.

Other sources, and how each was checked, are listed in [docs/references.md](docs/references.md).
