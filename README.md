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

Battery size, efficiency and degradation cost are options (`--puissance`, `--energie`, `--rendement`, `--usure`). Tables and chart are written to `output/`.

---

## Author

**Paul Roseau** | MSc Energy Management, ESCP Business School

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Profile-0077B5?style=flat&logo=linkedin)](https://www.linkedin.com/in/paul-roseau-ba6a96174)
[![GitHub](https://img.shields.io/badge/GitHub-Portfolio-181717?style=flat&logo=github)](https://github.com/Paul-Roseau)
