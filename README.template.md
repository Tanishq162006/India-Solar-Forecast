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

{% set w = bb('scaled_persistence', 'winner@corrected') %}
### Blind test

The models were chosen on 2024 data and scored once on {{ num(blind().days_scored) }} unseen days, {{ day(blind().first) }} to {{ day(blind().last) }}, under rules written beforehand ([docs/blind_test_plan.md](docs/blind_test_plan.md)). The selected model's error was {{ pct(w.skill) }} below a simple rule (95% interval {{ pct(w.skill_lo) }} to {{ pct(w.skill_hi) }}). Its advantage faded during 2026 unless it was refitted each month.

{{ table_blind() }}

### First test

Forecasts are issued at {{ cfg.issue_hour_ist }}:00 for the next day (IST). The models were frozen on 2024 data and scored on {{ day(cfg.splits.test[0]) }} to {{ day(cfg.splits.test[1]) }}. The baseline, chosen on 2024 data, is: {{ name(baseline) }}.

{{ table_points(all_rows=True) }}

{{ table_boot() }}

{{ table_quantiles() }}

{{ fig('example_week', 'Observed output, forecasts and 80% band for one week of the test period') }}

### Model experiment

{{ exp().n_types }} types of learned model were tuned and compared on 2024 data under rules fixed in advance ([docs/experiment_plan.md](docs/experiment_plan.md)). The 2025 column is a follow-up comparison, because earlier 2025 scores were already known.

{{ table_experiment() }}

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

Without step 1, the pipeline still trains and evaluates the lag-only models. `train` uses data before {{ day(cfg.splits.test[0]) }} only and writes `artifacts/freeze.json`; `evaluate` refuses to run if the configuration or models have changed since.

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

- The source does not document its publication delay; the replay assumes {{ cfg.reporting_lag_hours }} hours. A label h means the average from h:00 to h+1:00 IST, established by comparison with 15-minute Grid-India readings.
- Accuracy is in MW. Readings are not summed into energy, and scheduling losses are weighted MW deviations, not money.
- The workbook contains impossible night-time readings and stuck telemetry. {{ num(audit.flags.implausible) }} of {{ num(audit.rows) }} hours are flagged and not scored; raw values are kept.
- The models were fitted on less than one year of data and lose accuracy as they age.
- Interval coverage is measured, not guaranteed, because the data are dependent over time.{% if wx %}
- Weather comes from {{ cfg.weather.sites_primary | length }} unweighted points, not a capacity-weighted national measure.{% else %}
- The weather data gate has the status "{{ summary.weather_gate }}", so only lag-only models are reported.{% endif %}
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
