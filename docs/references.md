# References and what was checked

Checked on 26 December 2026. No full text is redistributed here. The levels used here and in [`literature.csv`](literature.csv) are:

- **Full text:** the document or page itself was opened and the passages relied on were read. The tables name the sections where only part was read.
- **Abstract:** the abstract or summary was read, not the full paper.
- **Record only:** authors, title, year and venue were confirmed. No finding is taken from the source itself.

## Closest prior work

| Source | Status | How it was checked | Limits on use |
|---|---|---|---|
| Kovi, V. L. S., & Perla, R. K. (2026). *Probabilistic day-ahead solar power forecasting using gradient boosting-based quantile regression under practical computational constraints.* SSRN preprint. [doi:10.2139/ssrn.6314965](https://doi.org/10.2139/ssrn.6314965) | **Record and abstract verified; full text not read** | papers.ssrn.com returned 403. The [Crossref record](https://api.crossref.org/works/10.2139/ssrn.6314965) gives title, authors, year and abstract; [OpenAlex](https://api.openalex.org/works/doi:10.2139/ssrn.6314965) agrees and lists it as a preprint. | The abstract says "grid-level" generation and does not name India or the period. The reference list in its Crossref record cites the Mukherjee et al. dataset, and Kovi published a processed series drawn from that dataset (see below). That the paper uses the same national series is therefore very probable but **inferred**. No numbers are quoted. |
| Subramanian, E., Karthik, M. M., Krishna, G. P., Prasath, D. V., & Kumar, V. S. (2023). *Solar power prediction using machine learning.* [arXiv:2303.07875](https://arxiv.org/abs/2303.07875) | Record and abstract verified | arXiv abstract page | The abstract reports AUC, precision, recall and F1. These cannot be compared with errors in MW. |

## Methods

| Source | Status | How it was checked |
|---|---|---|
| Koenker, R., & Bassett, G. (1978). Regression quantiles. *Econometrica*, 46(1), 33–50. [doi:10.2307/1913643](https://doi.org/10.2307/1913643) | Record verified | Crossref (first page 33); [Econometric Society listing](https://www.econometricsociety.org/publications/econometrica/browse/1978/01/01/regression-quantiles) for the issue |
| Friedman, J. H. (2001). Greedy function approximation: A gradient boosting machine. *Annals of Statistics*, 29(5), 1189–1232. [doi:10.1214/aos/1013203451](https://doi.org/10.1214/aos/1013203451) | Record and abstract verified | Crossref |
| Romano, Y., Patterson, E., & Candès, E. J. (2019). Conformalized quantile regression. *NeurIPS 32*. [arXiv:1905.03222](https://arxiv.org/abs/1905.03222) | Record verified | arXiv page and [NeurIPS proceedings page](https://proceedings.neurips.cc/paper/2019/hash/5103c3584b063c431bd1268e9b5e76fb-Abstract.html) |
| Barber, R. F., Candès, E. J., Ramdas, A., & Tibshirani, R. J. (2023). Conformal prediction beyond exchangeability. *Annals of Statistics*, 51(2), 816–845. [doi:10.1214/23-AOS2276](https://doi.org/10.1214/23-AOS2276) | Record and abstract verified | Crossref. The abstract states that the usual validity result relies on exchangeability. |
| Chernozhukov, V., Fernández-Val, I., & Galichon, A. (2010). Quantile and probability curves without crossing. *Econometrica*, 78(3), 1093–1125. [doi:10.3982/ECTA7880](https://doi.org/10.3982/ECTA7880) | Record verified | Crossref (title, volume, pages) and [MIT DSpace](https://dspace.mit.edu/handle/1721.1/73048) (authors), through search results |
| Künsch, H. R. (1989). The jackknife and the bootstrap for general stationary observations. *Annals of Statistics*, 17(3), 1217–1241. [doi:10.1214/aos/1176347265](https://doi.org/10.1214/aos/1176347265) | Record and abstract verified | Crossref. The abstract describes resampling blocks of consecutive observations. |
| Sengupta, M., Habte, A., Wilbert, S., Gueymard, C., Remund, J., Lorenz, E., van Sark, W., & Jensen, A. R. (Eds.) (2024). *Best practices handbook for the collection and use of solar resource data for solar energy applications* (4th ed.). IEA-PVPS T16-6:2024, ISBN 978-3-907281-66-6. [PDF](https://iea-pvps.org/wp-content/uploads/2024/09/Best-Practices-Handbook-for-the-Collection-and-Use-of-Solar-Resource-Data-for-Solar-Energy-Applications-Fourth-Edition-.pdf) | Record and cited passages verified | Read in the PDF: title pages, Section 9.2.1 (persistence as reference; scaled variants) and Section 9.4.3 (weather models beat persistence from the first day ahead, at sites in the United States, Canada and Europe). The rest was not read. |
| Steinwart, I., & Christmann, A. (2011). Estimating conditional quantiles with the help of the pinball loss. *Bernoulli*, 17(1), 211–225. [doi:10.3150/10-BEJ267](https://doi.org/10.3150/10-BEJ267) | Record, abstract and Section 1 verified | [arXiv:1102.2101](https://arxiv.org/abs/1102.2101) and OpenAlex, 28 December 2026 |

The pages of the 1978 article and the authors of the 2010 article are missing from their Crossref records; they come from search summaries of the publisher and repository pages.

## Data

| Source | Status | Notes |
|---|---|---|
| Mukherjee, D., Kalita, K., & Kumar, S. (2025). *Electricity Demand, Solar and Wind Generation Data (September 2021–June 2025) of India at 1-hour interval* (V2). Mendeley Data. [doi:10.17632/y58jknpgs8.2](https://doi.org/10.17632/y58jknpgs8.2) | Verified on the dataset page and in the [DataCite record](https://api.datacite.org/dois/10.17632/y58jknpgs8.2) | CC BY 4.0. Attributed to the North-Eastern Regional Load Despatch Centre, Grid-India. The description ends at December 2023, the title at June 2025. **Time zone and averaging are not stated.** |
| NOAA Global Forecast System on AWS, [registry page](https://registry.opendata.aws/noaa-gfs-bdp-pds/) | Terms verified | Open to the public, attribution requested. No implied endorsement, and modified data may not be presented as original. |
| NASA POWER hourly surface shortwave data, [source page](https://power.larc.nasa.gov/docs/methodology/data/sources_fluxes/) and [referencing page](https://power.larc.nasa.gov/docs/referencing/) | Verified on both pages | Hourly values come from CERES SYN1deg on a 1° grid. NASA's own validation gives an hourly error (RMSE) of 12.6% against ground stations, so the series is an estimate. The acknowledgement NASA asks for is given in the report's reference. |
| Ullah, M. H., et al. (2025). *Global Day-Ahead Electricity Price Dataset* (V3). [doi:10.17632/s54n4tyyz4.3](https://doi.org/10.17632/s54n4tyyz4.3) | Verified on the dataset page and in DataCite | CC BY 4.0. The page names regions, not individual markets, and does not state how the Indian prices were obtained. The project also holds [CERC market monitoring reports](https://cercind.gov.in/report_MM.html), which CERC allows to be used with acknowledgement. |
| Indian Energy Exchange, [day-ahead market page](https://www.iexindia.com/products/day-ahead-market) | Page read, 28 December 2026 | Describes a double-sided closed auction for the next day. No price data was taken from the site. |
| CERC, [Indian Electricity Grid Code Regulations, 2023](https://cercind.gov.in/regulations/180-Regulations.pdf) | Regulation 49(1)(m) read | Bidding for the day-ahead market is open from 10:00 to 11:00 on the previous day. |
| MNRE, [state-wise installed renewable capacity as on 31 October 2026](https://mnre.gov.in/static/uploads/2026/12/06c017ce83d81ddc72fcfd3dec90f0d3.pdf) | Table read | Used in `future_work.md` only. Shares of the three states are the project's own arithmetic: 97,100 of 174,547 MW. |
| Hunt, K., & Bloomfield, H. (2023). *Historical and modelled renewable energy production for India.* [Zenodo 7824872](https://zenodo.org/records/7824872) | Record page read | CC BY 4.0. Files were not opened. |
| ECMWF [open data](https://ecmwf.int/en/forecasts/datasets/open-data) and [CAMS forecasts](https://www.ecmwf.int/node/37307) | Pages read | ECMWF keeps about the last 12 runs on its own site. The depth of cloud copies and the start of the CAMS forecast archive were not confirmed. |
| *Indian Energy Generation Observatory*, [IEEE DataPort](https://ieee-dataport.org/documents/indian-energy-generation-observatory-multi-source-dataset-energy-generation-power-supply) | Page read | Covers October 2025 to October 2026. Licence not stated; files not opened. |
| *Historical data of photovoltaic energy generation in India*, [IEEE DataPort](https://ieee-dataport.org/documents/historical-data-photovoltaic-pv-energy-generation-india) | Page read | A 72 kWp plant in Karnataka. Subscription required; a commenter reports that no data file is available. |
| Grid-India presentation in [Forum of Regulators meeting 91](https://forumofregulators.gov.in/Data/Meetings/Minutes/91.pdf#page=16) | Checked at the start of the project (`data/raw/operational_gate/README.md`), not again here | Supports the clock and scale of the workbook. Does not establish the time zone or interval convention. |

## Context

| Source | Status | Notes |
|---|---|---|
| Jain, T. (2026). *Solar expansion and climate justice in India: Who benefits, who bears the costs?* Unpublished coursework | Read in full | Private and not distributed. Cited by page. |
| Meadows, D. (1999). *Leverage points: Places to intervene in a system.* Sustainability Institute. [Web version](https://donellameadows.org/archives/leverage-points-places-to-intervene-in-a-system/) | List order verified | Revised 12-item list: rules 5, information flows 6. The web page shows no date; year and publisher follow the course paper. |

## Sources added for the literature review

Findings and relevance are in [`literature.csv`](literature.csv).

| Source | Read | How it was checked | Limits |
|---|---|---|---|
| Denholm et al., Overgeneration from Solar Energy in California (NREL) (2015). [Link](https://doi.org/10.2172/1226167) | Abstract | Report PDF: abstract and background |  |
| Palchak et al., Greening the Grid, Vol. I: National Study (2017). [Link](https://doi.org/10.2172/1369138) | Abstract | OpenAlex abstract, and parts of the [Executive Summary](https://doi.org/10.2172/1393626) | A modelling study of a future year |
| Joshi & Inskeep, Institutional Framework of Variable Renewable Energy Forecasting in India (NREL) (2023). [Link](https://doi.org/10.2172/1985623) | Full text | Report PDF: Section 2 and recommendations | Its error figures do not state the normalisation, so none is quoted |
| Central Electricity Regulatory Commission, Deviation Settlement Mechanism Regulations (2024). [Link](https://cercind.gov.in/regulations/192-Noti.pdf) | Full text | Regulation PDF: clauses 1–10 | Later amendments and the order setting the 2026 formula were not opened |
| Forum of Regulators, Model Regulations on Forecasting, Scheduling and Deviation Settlement of Wind and Solar (2015). [Link](https://forumofregulators.gov.in/Data/study/MR.pdf) | Full text | PDF: definitions and charge tables | States may have adopted different versions |
| Shah & Ewen, Beyond capacity (Ember) (2026). [Link](https://ember-energy.org/latest-insights/beyond-capacity-why-indias-power-system-must-get-flexible-to-harness-its-solar-potential/) | Full text | Web page and report PDF: summary, curtailment and compensation sections | The curtailed energy and compensation are Ember's estimates |
| Hunt & Bloomfield, Quantifying renewable energy potential and realized capacity in India (2024). [Link](https://doi.org/10.1002/met.2196) | Abstract | OpenAlex abstract |  |
| Lorenz et al., Irradiance forecasting for the power prediction of grid-connected photovoltaic systems (2009). [Link](https://doi.org/10.1109/jstars.2009.2020300) | Abstract | OpenAlex abstract |  |
| Mathiesen & Kleissl, Evaluation of numerical weather prediction for intra-day solar forecasting (2011). [Link](https://doi.org/10.1016/j.solener.2011.02.013) | Full text | Repository copy: abstract and conclusions | Focus on forecasts within the day, United States |
| Perez et al., Comparison of numerical weather prediction solar irradiance forecasts in the US, Canada and Europe (2013). [Link](https://doi.org/10.1016/j.solener.2013.05.005) | Record only | OpenAlex record; result read in the IEA handbook, Section 9.4.3 |  |
| Krishnan & Kumar, Prediction of Global Horizontal Irradiance for Composite Climatic Zone in India (2025). [Link](https://doi.org/10.52825/solarpaces.v2i.798) | Abstract | OpenAlex abstract |  |
| Bergin et al., Large reductions in solar energy production due to dust and particulate air pollution (2017). [Link](https://doi.org/10.1021/acs.estlett.7b00197) | Abstract | OpenAlex abstract |  |
| Rieger et al., Impact of the 4 April 2014 Saharan dust outbreak on photovoltaic power generation in Germany (2017). [Link](https://doi.org/10.5194/acp-17-13391-2017) | Abstract | OpenAlex abstract |  |
| Wang et al., Moving beyond the aerosol climatology of WRF-Solar (2024). [Link](https://doi.org/10.1175/waf-d-23-0203.1) | Abstract | OSTI abstract |  |
| Hou et al., Assessment of aerosol optical depth forecast for day-ahead clear-sky direct irradiance (2025). [Link](https://doi.org/10.5194/amt-18-4543-2025) | Abstract | OpenAlex abstract |  |
| Kumar et al., Improving aerosol–radiation interactions in the operational forecasting system: AIRWISE (2026). [Link](https://doi.org/10.5194/acp-26-13189-2026) | Full text | Journal page, most of the text | No solar power evaluated |
| Lanzilao & Meyer, Intraday spatiotemporal PV power prediction at national scale (2026). [Link](https://arxiv.org/abs/2601.04751) | Abstract | Abstract on arXiv |  |
| Chow et al., Intra-hour forecasting with a total sky imager (2011). [Link](https://doi.org/10.1016/j.solener.2011.08.025) | Record only | OpenAlex record |  |
| Klima & Apt, Geographic smoothing of solar PV: results from Gujarat (2015). [Link](https://doi.org/10.1088/1748-9326/10/10/104001) | Abstract | OpenAlex abstract |  |
| Mayer & Gróf, Extensive comparison of physical models for photovoltaic power forecasting (2021). [Link](https://doi.org/10.1016/j.apenergy.2020.116239) | Abstract | OpenAlex abstract |  |
| Fonseca et al., Regional forecasts of photovoltaic power generation according to different data availability scenarios (2015). [Link](https://doi.org/10.1002/pip.2528) | Abstract | OpenAlex abstract |  |
| Pierro et al., Regional Solar Power Forecasting (IEA PVPS Task 16) (2020). [Link](https://iea-pvps.org/wp-content/uploads/2020/07/IEA_PVPS_T16_regional_forecast.pdf) | Abstract | Report PDF: executive summary only | Skill uses the report's own reference |
| Pierro et al., Impact of PV/Wind Forecast Accuracy and National Transmission Grid Reinforcement on the Italian Electric System (2022). [Link](https://doi.org/10.3390/en15239086) | Full text | Journal page, most of the text | Abstract and body give different savings figures, so none is quoted |
| Berlanger et al., Tree-Based Forecasting of Day-Ahead Solar Power Generation from Granular Meteorological Features (2024). [Link](https://doi.org/10.1080/26941899.2024.2426786) | Full text | arXiv version (2312.00090) | Uses reconstructed weather, not forecasts |
| Danner & de Meer, Two-Stage Photovoltaic Forecasting (2026). [Link](https://arxiv.org/abs/2603.04132) | Abstract | Abstract on arXiv |  |
| Antonanzas et al., Review of photovoltaic power forecasting (2016). [Link](https://doi.org/10.1016/j.solener.2016.06.069) | Record only | OpenAlex record |  |
| Yang et al., History and trends in solar irradiance and PV power forecasting (2018). [Link](https://doi.org/10.1016/j.solener.2017.11.023) | Full text | Repository copy: selected sections |  |
| Yang et al., Verification of deterministic solar forecasts (2020). [Link](https://doi.org/10.1016/j.solener.2020.04.019) | Abstract | Semantic Scholar abstract; Crossref record |  |
| Yang, A guideline to solar forecasting research practice (ROPES) (2019). [Link](https://doi.org/10.1063/1.5087462) | Abstract | OpenAlex abstract |  |
| Yang, Standard of reference in operational day-ahead deterministic solar forecasting (2019). [Link](https://doi.org/10.1063/1.5114985) | Abstract | OpenAlex abstract |  |
| Hong et al., Probabilistic energy forecasting: Global Energy Forecasting Competition 2014 and beyond (2016). [Link](https://doi.org/10.1016/j.ijforecast.2016.02.001) | Abstract | RePEc abstract |  |
| Markovics & Mayer, Comparison of machine learning methods for photovoltaic power forecasting (2022). [Link](https://doi.org/10.1016/j.rser.2022.112364) | Abstract | OpenAlex abstract |  |
| Visser et al., Benchmark analysis of day-ahead solar power forecasting techniques using weather predictions (2019). [Link](https://doi.org/10.1109/pvsc40753.2019.8980899) | Abstract | OpenAlex abstract |  |
| Visser et al., Operational day-ahead solar power forecasting for aggregated PV systems (2022). [Link](https://doi.org/10.1016/j.renene.2021.10.102) | Abstract | OpenAlex abstract |  |
| Perera et al., Day-ahead regional solar power forecasting with hierarchical temporal convolutional neural networks (2024). [Link](https://doi.org/10.1016/j.apenergy.2024.122971) | Abstract | OpenAlex abstract |  |
| Diebold, Comparing Predictive Accuracy, Twenty Years Later (2015). [Link](https://doi.org/10.1080/07350015.2014.983236) | Abstract | OpenAlex abstract |  |
| Gneiting & Raftery, Strictly Proper Scoring Rules, Prediction, and Estimation (2007). [Link](https://doi.org/10.1198/016214506000001437) | Abstract | OpenAlex abstract |  |
| Gneiting, Balabdaoui & Raftery, Probabilistic forecasts, calibration and sharpness (2007). [Link](https://doi.org/10.1111/j.1467-9868.2007.00587.x) | Abstract | OpenAlex abstract |  |
| Gneiting, Lerch & Schulz, Probabilistic solar forecasting: Benchmarks, post-processing, verification (2023). [Link](https://doi.org/10.1016/j.solener.2022.12.054) | Abstract | OpenAlex abstract |  |
| Gibbs & Candès, Adaptive Conformal Inference Under Distribution Shift (2021). [Link](https://arxiv.org/abs/2106.00170) | Abstract | Abstract on arXiv |  |
| Xu & Xie, Conformal Prediction for Time Series (2023). [Link](https://doi.org/10.1109/tpami.2023.3272339) | Abstract | OpenAlex abstract |  |
| Renkema, Visser & AlSkaif, Enhancing the reliability of probabilistic PV power forecasts using conformal prediction (2024). [Link](https://doi.org/10.1016/j.seja.2024.100059) | Abstract | OpenAlex abstract |  |
| Massidda & Marrocu, Quantile regression post-processing of weather forecast for short-term solar power probabilistic forecasting (2018). [Link](https://doi.org/10.3390/en11071763) | Abstract | OpenAlex abstract |  |
| Pinson, Chevallier & Kariniotakis, Trading wind generation from short-term probabilistic forecasts (2007). [Link](https://doi.org/10.1109/tpwrs.2007.901117) | Abstract | OpenAlex abstract |  |
| Brancucci Martinez-Anido et al., The value of day-ahead solar power forecasting improvement (2016). [Link](https://doi.org/10.1016/j.solener.2016.01.049) | Record only | OpenAlex record; publisher and NREL pages refused access |  |
| Hobbs et al., Using probabilistic solar power forecasts to inform flexible ramp product procurement for the California ISO (2022). [Link](https://doi.org/10.1016/j.seja.2022.100024) | Abstract | OpenAlex abstract |  |
| Kahrl et al., Solar and Wind Forecast Error Reserve Sharing in a Multi-Utility Region (2024). [Link](https://doi.org/10.2172/2475778) | Abstract | OpenAlex abstract |  |
| Ghosh, Bryant & Pillai, Who wins and who loses from renewable energy transition? (2022). [Link](https://doi.org/10.1080/14747731.2022.2038404) | Abstract | OpenAlex abstract |  |
| Stock & Sovacool, Left in the dark (2023). [Link](https://doi.org/10.1016/j.erss.2023.103285) | Abstract | Abstract, and introduction of the accepted manuscript |  |
| Haldar et al., Reimagining energy infrastructure for justice (2024). [Link](https://doi.org/10.1016/j.erss.2024.103645) | Abstract | OpenAlex abstract |  |
| Poojary et al., Just Transition Insights from India's 2050 MW Pavagada Solar Park (WRI) (2025). [Link](https://doi.org/10.46830/wriwp.21.00057) | Abstract | OpenAlex abstract |  |
| Misra & Agbaitoro, Mapping Human Rights Violations Connected to Renewable Energy Development in India (2025). [Link](https://doi.org/10.1017/bhj.2024.29) | Abstract | OpenAlex abstract |  |
| Kashwan, Climate Justice in the Global North (2021). [Link](https://doi.org/10.1525/cse.2021.1125003) | Abstract | OpenAlex abstract |  |
| Khar & Iychettira, No empty land (2026). [Link](https://doi.org/10.1016/j.erss.2026.104544) | Record only | OpenAlex record |  |
| Ortiz et al., An Artificial Intelligence Dataset for Solar Energy Locations in India (2022). [Link](https://doi.org/10.1038/s41597-022-01499-9) | Abstract | OpenAlex abstract |  |
| Kovi, Processed dataset used in Research study (Mendeley Data) (2026). [Link](https://doi.org/10.17632/496z37h76c.1) | Full text | Dataset page and DataCite record | CC BY 4.0. The page does not name the paper it supports |
| Agrawal, SolarCast-Grid (public code repository, not peer reviewed) (2026). [Link](https://github.com/PiyushAgrawal626/Short-Term-Electricity-Demand-and-Solar-Generation-Forecasting-for-Grid-Stability) | Full text | README, documentation and result tables | Not peer reviewed. All-hours errors and different cleaning; code not run |
| Mitra et al., Short-term PV power forecasting in India: recent developments and policy analysis (2022). [Link](https://doi.org/10.1007/s40095-021-00468-z) | Abstract | OpenAlex abstract; publisher page returned an error |  |
| Roy et al., Development of a day-ahead solar power forecasting model chain for a 250 MW PV park in India (2023). [Link](https://doi.org/10.1007/s40095-023-00560-6) | Abstract | OpenAlex abstract; publisher page returned an error |  |
| Naveen, Short-term and Medium-term Forecasting of Solar Energy (PhD viva abstract, IIT Delhi) (2026). [Link](https://home.iitd.ac.in/public/storage/viva_abstracts/viva/abstracts/2020ESZ8165_abstract.pdf) | Abstract | Abstract PDF on the institute's site | Full thesis not read |
| Sunil & Rashad, First Operational Verification of a Kilometre-Scale Regional Forecasting System for India (WeatherEx) (2026). [Link](https://arxiv.org/abs/2612.05112) | Full text | arXiv HTML version | Preprint; developers evaluate their own system |
| Power Grid Corporation of India, Renewable Energy Management Centers in India (slides) (2017). [Link](https://asiacleanenergyforum.adb.org/wp-content/uploads/2017/06/Renewable-Energy-Management-Centers-in-India.pdf) | Full text | Slides | Describes plans as of 2017 |
| Renewable Watch, report on the NISE and Grid-India agreement (2026). [Link](https://renewablewatch.in/2026/02/05/nise-and-nldc-ink-mou-for-solar-forecasting-system-research-project/) | Full text | Web page read | Statement by the organisation or trade press; no independent accuracy figures |
| Open Climate Fix, India project update (2025). [Link](https://www.openclimatefix.org/insights/accurate-forecasting-tools-are-essential-to-support-indias-renewables-boom) | Full text | Web page read | Statement by the organisation or trade press; no independent accuracy figures |
| Open Climate Fix and NESO, Quartz Solar (2025). [Link](https://www.openclimatefix.org/insights/neso-adopts-ai-solar-forecasting-control-room) | Full text | Web page read | Statement by the organisation or trade press; no independent accuracy figures |
| Sheffield Solar, PV_Live (2026). [Link](https://www.solar.sheffield.ac.uk/pvlive/) | Full text | Web page read | Statement by the organisation or trade press; no independent accuracy figures |
| Anderson et al., pvlib python: 2023 project update (2023). [Link](https://doi.org/10.21105/joss.05994) | Abstract | OpenAlex abstract |  |

Used in `future_work.md` or `extensions.csv` only: Di Fonzo & Girolimetto (2023), [doi:10.1016/j.solener.2023.01.003](https://doi.org/10.1016/j.solener.2023.01.003), abstract; Yagli et al. (2018), [doi:10.1109/pvsc.2018.8547846](https://doi.org/10.1109/pvsc.2018.8547846), abstract.

The report describes the Pavagada, Bhadla and Fatehgarh cases as the coursework presents them. The abstracts of Ghosh et al., Haldar et al. and Stock & Sovacool are consistent with that account. Khar & Iychettira could be confirmed as a record only.

## Searched for but not verified

These points are not used as evidence.

- The full text of Kovi & Perla (2026), and its test period and accuracy figures.
- A peer-reviewed study that forecasts all-India solar generation a day ahead from weather forecasts. None was found, which does not prove that none exists.
- An open source of measured hourly solar generation by Indian state, or for a large solar park. None was found. State reports of the Central Electricity Authority were listed in searches, but the files tried returned errors.
- Official pages describing solar forecasts by the India Meteorological Department or NCMRWF. Their role is known here only through Joshi & Inskeep (2023) and Roy et al. (2023).
- The CERC order of March 2026 on the deviation formula, seen only in search summaries that disagree on details.
- arXiv:2611.25894, which has been withdrawn and is not cited.
