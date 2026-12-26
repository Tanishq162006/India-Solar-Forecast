# Solar output and the day-ahead electricity price: rules written before the analysis (26 December 2026)

**Question.** Does India's solar output, and forecast sunlight in particular, move with the day-ahead price of electricity on the Indian Energy Exchange (IEX)?

**Price.** IEX day-ahead market clearing price, Rs/MWh, 15-minute blocks averaged to hours. Delivery days 16 January 2024 to 31 May 2025. The block stamped h:00 covers h:00 to h:15.

**Outcomes for each delivery day.** (1) mean price in solar hours, 10:00-15:00 starts; (2) mean price outside solar hours, 18:00-23:00 starts, as a comparison that sunlight should affect much less; (3) midday discount: solar-hour price divided by the full-day mean.

**What is known when bids are placed.** Bids for delivery day T close at 11:00 IST on T-1 (first written as "around noon"; corrected from the CERC Grid Code before publication, with no effect on the 10:00 readiness check). Prices for T-1 were published on T-2. The 00 UTC GFS run on T-1 is used, and the share of days on which the archive shows it complete by 10:00 IST is reported. National solar output for T is not known and enters only the descriptive part.

**Part A, association.** Each variable is taken as a ratio to its mean over days T-2 to T-8, in logs, so shared trends and seasons largely drop out. Correlation of the solar-hour price with (i) forecast sunlight and (ii) recorded solar generation, with 95% intervals from 7-day blocks, for 2024 and 2025 separately and together. The same for evening prices. One regression adds demand, wind and weekend indicators, with autocorrelation-robust (7-lag) errors.

**Part B, prediction.** Target: log solar-hour price on T relative to the 7-day mean ending T-1. Models: last known price (T-1); 7-day mean; ridge on past prices and weekday; the same ridge plus forecast sunlight, cloud and temperature departures at 8 places' means. Fitted on 2024 (penalty chosen by expanding folds July-October 2024), refitted to December 2024, scored on January-May 2025 with paired 7-day block bootstrap. The result is reported whichever way it falls.

**Limits set in advance.** Association is not proof of cause: demand, coal supply, hydro and rules move prices as well. The exchange price has a regulatory ceiling. The exchange clears only part of India's electricity. Nothing here is investment advice, and no trading strategy is tested.
