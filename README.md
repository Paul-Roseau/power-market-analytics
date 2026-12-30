![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![pandas](https://img.shields.io/badge/pandas-2.1%2B-150458)
![Data](https://img.shields.io/badge/Data-ENTSO--E%20Transparency-2E7D32)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![tests](https://github.com/Paul-Roseau/power-market-analytics/actions/workflows/tests.yml/badge.svg)](https://github.com/Paul-Roseau/power-market-analytics/actions/workflows/tests.yml)

# Power Market Analytics

**Day-ahead power market analysis on ENTSO-E data: negative prices, solar capture rates and battery arbitrage**

## Overview

This project studies the **Polish day-ahead power market** from **1 January to 26 May 2026**, using ENTSO-E Transparency Platform data at 15-minute resolution.

The core idea is to:

> **Measure how far solar output now shapes day-ahead prices, and what a battery can earn by trading that daily price shape.**

The project provides:

* Price statistics: negative and zero prices, daily spread
* Solar capture price and capture rate by month
* Battery arbitrage revenue, from a first version to an exact dynamic-programming optimiser, and its sensitivity to battery duration
* Loaders for any bidding zone, from CSV exports of the platform or from the ENTSO-E API

It starts from a first set of scripts written in May 2026, kept unchanged in [`v1/`](v1).

![Day-ahead price and solar generation in Poland, 9 to 12 May 2026](results/figures/PL_week.png)

---

## Data

* **Source**: ENTSO-E Transparency Platform, *Energy Prices* (day-ahead) and *Actual Generation per Production Type*
* **Zone**: Poland (PL), local time Europe/Warsaw
* **Period**: 1 January to 26 May 2026, 146 days
* **Resolution**: 15 minutes for prices and generation
* Every series is stored in UTC and cut into days and months in local time, so the 23-hour day of the March clock change keeps its real length

CSV exports go in `data/`, which is not tracked. For the API, the key is read from the `ENTSOE_API_KEY` environment variable or from a `cle_api.txt` file next to the scripts, also not tracked.

---

## Methodology

### 1. Prices

* Share of quarter-hours with a negative price and with a zero price
* Daily spread: maximum minus minimum price of each local day

### 2. Solar Capture

* Prices and solar generation averaged to the hour
* Capture price: generation-weighted average price of each month
* Capture rate: capture price divided by the mean price of the month

### 3. Battery Arbitrage

* **Version 1** ([`v1/`](v1)): buys the n cheapest and sells the n most expensive quarter-hours of each day, with n = energy / (power x 15 minutes), ignoring order and losses
* **Optimiser**: exact dynamic programming over the state of charge and the energy already charged in the day, full power on each step, battery empty at the start and end of each day
* Round-trip efficiency applied on discharge, degradation cost per MWh discharged, daily cycle limit (energy charged in a day at most cycles x capacity)
* Four scenarios from version 1 to the full model, then batteries of 1, 2 and 4 hours with the full model
* Day-ahead prices are known in advance, so revenues are upper bounds for a day-ahead strategy

---

## Key Results

### Prices and Solar Capture

* Prices were **negative 5.2% of the time** and zero 0.9% of the time, down to -490 €/MWh, for a mean of 110.2 €/MWh and a mean daily spread of 177.9 €/MWh
* The **solar capture rate falls from 103% in January to 40% in April**: solar output then sold at 33.3 €/MWh against a mean price of 83.0 €/MWh
* On Sunday 10 May, the price stayed at or below zero from 10:15 to 16:45 while solar output peaked at 11.8 GW at noon (chart above)

| Month | Mean price (€/MWh) | Solar capture price (€/MWh) | Capture rate |
|---|---:|---:|---:|
| January | 143.3 | 147.4 | 102.9% |
| February | 115.7 | 97.3 | 84.1% |
| March | 104.6 | 57.2 | 54.7% |
| April | 83.0 | 33.3 | 40.1% |
| May (to 26th) | 103.2 | 59.3 | 57.5% |

![Solar capture price and capture rate by month](results/figures/PL_capture.png)

### Battery Arbitrage (1 MW / 2 MWh)

Revenues annualised over the 146 days.

| Scenario | k€ per MW per year | Cycles per day | vs version 1 |
|---|---:|---:|---:|
| 1. Version 1: no order, no losses | 109.5 | 1.0 | |
| 2. Chronological order, 1 cycle a day | 107.8 | 1.0 | -1.6% |
| 3. + 88% efficiency, 15 €/MWh degradation | 81.9 | 1.0 | -25.3% |
| 4. + up to 2 cycles a day | 91.9 | 1.6 | -16.1% |

* Chronological order costs only 1.6%: on 87 of the 146 days, the chronological optimum earns exactly the version 1 revenue
* Losses and degradation take a quarter of the version 1 revenue; a second cycle, used on 118 of the 146 days, recovers 10 k€ per MW per year

![Battery arbitrage revenue by scenario](results/figures/PL_battery.png)

### Battery Duration (full model)

| Duration | k€ per MW per year | k€ per MWh per year | Cycles per day |
|---|---:|---:|---:|
| 1 h | 52.9 | 52.9 | 1.7 |
| 2 h | 91.9 | 45.9 | 1.6 |
| 4 h | 144.0 | 36.0 | 1.3 |

* Going from 2 to 4 hours raises revenue per MW by 57% but cuts revenue per MWh of capacity by 22%: the extra hours trade a smaller price gap

![Battery revenue by duration](results/figures/PL_duration.png)

Full tables in [`results/results.md`](results/results.md).

---

## Limitations & Considerations

* **Sample**: five months of one zone, winter and spring only; annualised battery revenues carry this seasonality
* **Perfect foresight**: the optimiser knows the day-ahead prices in advance and the battery is a price-taker
* **Day-ahead only**: no intraday, balancing or ancillary-service revenues (FCR, aFRR), which a battery can stack with arbitrage
* **Daily optimisation**: the battery is empty at midnight, no energy carried from one day to the next
* **Costs**: degradation as a flat cost per MWh discharged; no grid fees, taxes or capacity market payments

---

## Extensions

* **Day-ahead vs intraday**: rerun the optimiser on intraday continuous prices to measure what a second trading stage adds to day-ahead arbitrage
* **Forecast error**: replace perfect foresight with a price forecast, such as the previous day's profile, and measure the revenue lost
* **Spain and Portugal** through the API (`python run_analysis.py --zones ES PT`), with the comparison of the two zones already in `analytics.py`
* **Ancillary services**: stack FCR and aFRR capacity revenues with arbitrage
* **Full year** once the 2026 data is complete

---

## Project Structure

```
power-market-analytics/
├── v1/                 # first scripts, May 2026
├── sources.py          # ENTSO-E loaders (CSV and API)
├── battery.py          # battery arbitrage models
├── analytics.py        # market indicators and charts
├── run_analysis.py     # command-line entry point
├── test_battery.py     # tests of the battery models
├── test_sources.py     # tests of the CSV loaders
├── test_analytics.py   # tests of the market indicators
├── results/            # Polish results: results.md and figures/
├── requirements.txt
└── LICENSE
```

---

## Running the Project

```bash
pip install -r requirements.txt

# CSV exports (Poland)
python run_analysis.py --csv PL data/<prices>.csv data/<generation>.csv --semaine 2026-05-09 2026-05-12

# API (Spain and Portugal)
python run_analysis.py --zones ES PT --start 2026-01-01 --end 2026-09-01

# Tests
pip install -r requirements-dev.txt
python -m pytest
```

Battery size, efficiency and degradation cost are options (`--puissance`, `--energie`, `--rendement`, `--usure`), as are the durations compared (`--durees`, 1, 2 and 4 hours by default). Tables, charts and a `results.md` report are written to `output/`; the Polish results in [`results/`](results) come from the first command with `--sortie results`.

The tests run on every push with GitHub Actions. They check the dynamic programme against an exhaustive search over every charge and discharge sequence on short days, the state of charge, the cycle limit, flat prices, and the upper bound given by version 1 without losses. They also read small ENTSO-E exports written on the fly, across both clock changes (23- and 25-hour days at quarter-hour steps), and check the solar capture rate against a calculation done by hand over two days.

---

## Author

**Paul Roseau** | MSc Energy Management, ESCP Business School

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Profile-0077B5?style=flat&logo=linkedin)](https://www.linkedin.com/in/paul-roseau-ba6a96174)
[![GitHub](https://img.shields.io/badge/GitHub-Portfolio-181717?style=flat&logo=github)](https://github.com/Paul-Roseau)
