![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![pandas](https://img.shields.io/badge/pandas-2.1%2B-150458)
![Data](https://img.shields.io/badge/Data-ENTSO--E%20Transparency-2E7D32)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

# Power Market Analytics

**Day-ahead power market analysis on ENTSO-E data: negative prices, solar capture rates and battery arbitrage**

---

## Overview

The project starts from a first set of scripts written in May 2026 on Polish day-ahead prices, kept unchanged in [`v1/`](v1), and turns them into modules that work for any bidding zone published on the ENTSO-E Transparency Platform:

* **`sources.py`**: day-ahead prices and generation per production type, from CSV exports of the platform or from the API, every series indexed in UTC so that clock changes never shift a trading day
* **`battery.py`**: battery arbitrage revenue, from the first version (cheapest quarter-hours bought, most expensive sold) to an exact dynamic-programming optimiser with chronological order, state of charge, round-trip efficiency, degradation cost and a daily cycle limit
* **`analytics.py`**: price statistics (negative and zero prices, daily spread), solar capture price and capture rate by month, comparison of two zones
* **`run_analysis.py`**: command-line entry point, one zone at a time

The battery models use the day-ahead prices as known in advance, so their revenues are upper bounds for a day-ahead strategy.

---

## Project Structure

```
power-market-analytics/
├── v1/                 # first scripts, May 2026
├── sources.py          # ENTSO-E loaders (CSV and API)
├── battery.py          # battery arbitrage models
├── analytics.py        # market indicators and chart
├── run_analysis.py     # command-line entry point
├── results/            # Polish results: results.md and figures/
├── requirements.txt
└── LICENSE
```

---

## Data

* **Day-ahead prices**: ENTSO-E Transparency Platform, *Energy Prices* export (quarter-hourly for Poland in 2026)
* **Generation**: *Actual Generation per Production Type* export

CSV exports go in `data/`, which is not tracked. For the API, the key is read from the `ENTSOE_API_KEY` environment variable or from a `cle_api.txt` file next to the scripts, also not tracked.

---

## Running the Project

```bash
pip install -r requirements.txt

# CSV exports (Poland)
python run_analysis.py --csv PL data/<prices>.csv data/<generation>.csv --semaine 2026-05-09 2026-05-12

# API (Spain and Portugal)
python run_analysis.py --zones ES PT --start 2026-01-01 --end 2026-09-01
```

Battery size, efficiency and degradation cost are options (`--puissance`, `--energie`, `--rendement`, `--usure`), as are the durations compared (`--durees`, 1, 2 and 4 hours by default). Tables, charts and a `results.md` report are written to `output/`; the Polish results in [`results/`](results) come from the first command with `--sortie results`.

---

## Key Results (Poland, 1 January to 26 May 2026)

146 days of 15-minute day-ahead prices; full tables in [`results/results.md`](results/results.md).

* **Negative prices**: 5.2% of the time, down to -490 €/MWh, for a mean price of 110.2 €/MWh and a mean daily spread of 177.9 €/MWh.
* **Solar cannibalisation**: the solar capture rate falls from 103% in January to 40% in April, when solar output captured 33.3 €/MWh against a mean price of 83.0 €/MWh.
* **Battery arbitrage (1 MW / 2 MWh)**: the first version earns 109.5 k€ per MW per year, annualised over the 146 days. Chronological order costs 1.6%, an 88% round-trip efficiency and a 15 €/MWh degradation cost bring revenue down to 81.9 k€, and up to two cycles a day lift it back to 91.9 k€ (1.6 cycles a day on average).
* **Battery duration**: with the same model, a 4-hour battery earns 144.0 k€ per MW per year against 91.9 k€ for 2 hours (+57%), but 36.0 k€ per MWh of capacity against 45.9 k€ (-22%); a 1-hour battery earns 52.9 k€.

On Sunday 10 May, the price stayed at or below zero from 10:15 to 16:45 while solar output peaked at 11.8 GW at noon:

![Day-ahead price and solar generation in Poland, 9 to 12 May 2026](results/figures/PL_week.png)

![Solar capture price and capture rate by month](results/figures/PL_capture.png)

![Battery arbitrage revenue by scenario](results/figures/PL_battery.png)

![Battery revenue by duration](results/figures/PL_duration.png)

---

## Author

**Paul Roseau** | MSc Energy Management, ESCP Business School

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Profile-0077B5?style=flat&logo=linkedin)](https://www.linkedin.com/in/paul-roseau-ba6a96174)
[![GitHub](https://img.shields.io/badge/GitHub-Portfolio-181717?style=flat&logo=github)](https://github.com/Paul-Roseau)
