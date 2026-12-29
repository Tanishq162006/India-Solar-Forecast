# Raw data

- `raw_2024_2025.xlsx`: hourly national demand, solar and wind for India, 1 January 2024 to 24 June 2025. Mukherjee, D., Kalita, K., & Kumar, S. (2025), Mendeley Data V2, <https://doi.org/10.17632/y58jknpgs8.2>, CC BY 4.0. The workbook is unchanged and its SHA-256 matches the publisher's (`manifest.json`).
- `weather_sample.json`: Open-Meteo Single Runs API, ECMWF IFS run of 1 July 2024 00:00 UTC, 72 hours at three places. CC BY 4.0. It may be a retrospective hindcast and is not used in any result.
- `development_replay_2024-07-02.csv`: 24 hours of solar output joined to that sample, an early check of the data join. Its timing follows the first assumption about hour labels.
- `operational_gate/`: one archived GFS field, used to check that past forecasts can be recovered as issued.
- `prices/`: monthly market reports of the Central Electricity Regulatory Commission and the country file of Ullah et al. (2025), <https://doi.org/10.17632/s54n4tyyz4.3>. Sources and checksums are in `prices/manifest.json`.

The workbook holds 12,984 consecutive hourly records with no duplicates or gaps, followed by six footer rows. Of these, 499 are negative (3.84%) and 202 are exactly zero. Raw values are kept; the rules for flagging readings are in `config/experiment.yaml`.
