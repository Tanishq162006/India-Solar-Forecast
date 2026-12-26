# Solar output and market prices

Sources were checked on 26 December 2026. This note describes markets. It is not investment advice.

## Which instruments could respond

The project's data run from 1 January 2024 to 24 June 2025.

| Instrument | How solar output could affect it | Overlap with the data | Usable here? |
|---|---|---|---|
| Day-ahead market (DAM), Indian Energy Exchange (IEX) | More midday supply at near-zero running cost can displace dearer plants and lower the clearing price | Full; 15-minute prices found to 31 May 2025 | Yes, the main series |
| Green day-ahead market, on IEX since 27 October 2021 [1] | Sellers offer renewable power directly | Full; daily prices only | Secondary |
| Real-time market, since 1 June 2020 [1] | Responds to solar forecast errors close to delivery | Full; daily prices only | Secondary |
| MCX electricity futures, from 10 July 2025 [2] | Indirect: settle on a monthly volume-weighted average of IEX day-ahead prices [3] | None | No |
| NSE electricity futures, from 14 July 2025 [2] | Indirect: settle on a monthly average day-ahead price; secondary sources disagree on the exchange used [2, 3] | None | No |
| IEX Ltd shares | Weak and indirect, see below | Full | Not a price link |

Futures settle on monthly averages, so one sunny day has little weight in them. Both contracts also began after the solar data end.

IEX Ltd earns fees on volume, not on the price of power. The regulator's fee order describes charges of up to 2 paise per kWh on each side of a trade [4]. Rule changes can matter far more than weather: the shares fell as much as 29.5% on 24 July 2025, after the regulator ordered steps towards market coupling, which would pool bids across exchanges [5].

## Price data

Block prices come from an open dataset by Ullah et al. (CC BY 4.0) [6]. It holds 49,632 blocks from 1 January 2024 to 31 May 2025, with no gaps or duplicates. Daily prices and volumes come from monthly reports of the Central Electricity Regulatory Commission (CERC) and cover all 541 days [7].

The two sources agree on the daily minimum on 510 of 517 shared days and on the daily maximum on 513. The differing days fall in months when CERC reports congestion, which suggests, but does not prove, that the open dataset holds the unconstrained price. CERC's averages are weighted by volume and are often lower than a simple average.

Bids are limited to Rs 0-10 per kWh [8]. In this dataset 15.7% of blocks sit at the ceiling. There the price cannot rise further.

IEX's own site was not used for data, because its terms bar downloading or extracting content without permission.

## Timing

Day-ahead bids for delivery day D+1 are accepted from 10:00 to 11:00 on day D [9, 10]. Final schedules are due by 13:00 [9]. The project's main forecast is issued at 18:00 on day D, after that auction has closed. It could not have informed those bids.

A fair test of day-ahead prices must therefore use only information available before 11:00 on day D. The real-time market stays open later: its first session for D+1 runs from 22:45 to 23:00 on day D, and sessions repeat every half hour [9].

## Results

Rules were written before the analysis (`market_plan.md`). Prices run to 31 May 2025.

- **Level.** In January to May 2025 power averaged about Rs 2.2 per kWh in the hour from 13:00 and Rs 8.2 in the hour from 19:00.
- **Day to day.** Forecast sunlight and the solar-hour price, both relative to the previous week, are almost uncorrelated. With demand, wind and weekends held fixed, 10% more sunlight goes with a solar-hour price about 3% lower. No such effect appears in the evening.
- **Prediction.** Adding forecast sunlight to a model of past prices did not lower its error.

Exact figures and intervals are in the report (section on the electricity price) and `artifacts/corrected/tables/market_*.csv`. A public [replication package](https://github.com/avira0987nigam-svg/india-solar-iex-price-effect) by Nigam (2026) studies the same link with hourly prices from April 2022 to May 2025 and reports about 9% lower prices per additional 10 GW of solar (README read; paper unpublished). The price link is therefore not a new idea here.

## What earlier work found

| Study | Finding | What was read |
|---|---|---|
| Nibedita and Irfan (2022), India [11] | In 15-minute data for 2020-21, falls in solar and wind output moved prices more, and for longer, than rises | Abstract |
| Jain and Shrimali (2022), Madhya Pradesh [12] | Renewables could cut one utility's power purchase costs by up to 11% | Abstract |
| Sanyal and Dev (2026), India [13] | The lowest average solar-hour price in May fell from Rs 2.81 per kWh in 2023 to Rs 1.32 in 2025 | Price section |
| Rao (2025), India [14] | Solar output and price correlate at -0.63 over three months; the paper has internal inconsistencies | Most of the text, by automated summary |
| Cludius et al. (2014), Germany [15] | Wind and solar lowered spot prices by about 6 EUR/MWh in 2010 and 10 in 2012 | Abstract |
| Clò et al. (2015), Italy [16] | One more GWh of solar (hourly average) lowered prices by about 2.3 EUR/MWh | Abstract |
| Hirth (2013), Europe [17] | The market value of solar falls as its share grows | Abstract |

## Limits

Prices also depend on demand, coal supply, hydro output and rules. A link between solar output and price is not proof of cause.

## Sources

1. CERC, [Report on Short-term Power Market in India, 2024-25](https://cercind.gov.in/2025/market_monitoring/Annual-Report-2024-25.pdf), pp. 19-20.
2. [Zerodha, launch note](https://zerodha.com/z-connect/updates/mcx-launches-electricity-futures-elecdmbl) and [support page](https://support.zerodha.com/category/trading-and-markets/trading-faqs/f-otrading/articles/electricity-futures) (names IEX for both contracts).
3. [Angel One, contract comparison](https://www.angelone.in/news/from-utility-to-trading-electricity-is-now-a-tradeable-asset) (names Power Exchange India for NSE). The exchanges' own specifications could not be opened.
4. CERC, [Order in Petition 143/MP/2022](https://cercind.gov.in/2023/orders/143-MP-2022-others.pdf).
5. [Business Today, 25 July 2025](https://businesstoday.in/markets/stocks/story/detailed-impact-assessment-iex-shares-update-on-market-coupling-stock-in-focus-486231-2025-07-25).
6. Ullah et al. (2025), [doi:10.17632/s54n4tyyz4.3](https://doi.org/10.17632/s54n4tyyz4.3).
7. CERC, monthly reports for [2024](https://cercind.gov.in/report_MM-2024.html) and [2025](https://cercind.gov.in/report_MM-2025.html).
8. CERC, [Order in Petition 04/SM/2023](https://cercind.gov.in/2023/orders/04-SM-2023.pdf), 31 March 2023, in force "until further orders".
9. CERC, [Indian Electricity Grid Code 2023](https://cercind.gov.in/regulations/180-Regulations.pdf), Regulation 49(1)(m) and (q).
10. CERC, [Order in Petition 8/SM/2024](https://cercind.gov.in/2025/orders/8-SM-2024.pdf), 28 April 2025, Table 1.
11. [doi:10.1016/j.renene.2022.05.116](https://doi.org/10.1016/j.renene.2022.05.116)
12. [doi:10.1016/j.enpol.2022.113092](https://doi.org/10.1016/j.enpol.2022.113092)
13. [EAC-PM Working Paper 53/2026](https://eacpm.gov.in/wp-content/uploads/2026/07/2026.07.03_Working_Paper_Current.pdf)
14. [doi:10.5281/zenodo.18103918](https://doi.org/10.5281/zenodo.18103918)
15. [doi:10.1016/j.eneco.2014.04.020](https://doi.org/10.1016/j.eneco.2014.04.020)
16. [doi:10.1016/j.enpol.2014.11.038](https://doi.org/10.1016/j.enpol.2014.11.038)
17. [doi:10.1016/j.eneco.2013.02.004](https://doi.org/10.1016/j.eneco.2013.02.004)
