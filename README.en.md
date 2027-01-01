# Quant Dashboard · Local Market Monitoring Board

<div align="center">
  <div>
    <img alt="Python 3.7+" src="https://img.shields.io/badge/Python-3.7%2B-blue?style=flat-square&logo=python&logoColor=white" />
    <img alt="Backend: FastAPI" src="https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" />
    <img alt="Frontend: ECharts" src="https://img.shields.io/badge/Frontend-ECharts-E43961?style=flat-square" />
    <img alt="Local first" src="https://img.shields.io/badge/Local-First-brightgreen?style=flat-square" />
  </div>
  <div>
    <a href="https://github.com/mingpuwu/quant-dashboard">
      <img alt="GitHub stars" src="https://img.shields.io/github/stars/mingpuwu/quant-dashboard?style=flat-square" />
    </a>
    <a href="https://github.com/mingpuwu/quant-dashboard">
      <img alt="GitHub forks" src="https://img.shields.io/github/forks/mingpuwu/quant-dashboard?style=flat-square" />
    </a>
  </div>
  <br>
  <div>
    <img src="docs/logo.svg" width="520" alt="Quant Dashboard" />
  </div>
  <br>
  <div>
    <a href="README.md">简体中文</a> · <b>English</b> · <a href="README.zh-TW.md">繁體中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.fr.md">Français</a> · <a href="README.pt.md">Português</a> · <a href="README.ru.md">Русский</a> · <a href="README.ar.md">العربية</a> · <a href="README.hi.md">हिन्दी</a> · <a href="README.it.md">Italiano</a>
  </div>
</div>

**A stock market dashboard that runs on your own computer.** Open it in a browser to view market data, sentiment, national team holdings, macro indicators, small-cap anomalies, factor checkups, backtest results, and even write Python strategies for backtesting right in the page.

All data is stored in local files. No account registration and no cloud service required.

> This project is for personal learning and research only. It is not investment advice.

## Contents

- [Screenshots](#screenshots)
- [What It Can Do](#what-it-can-do)
- [Pages](#pages)
- [Getting Started](#getting-started)
- [Where the Data Comes From](#where-the-data-comes-from)
- [Factor Checkup](#factor-checkup)
- [Quant Backtest](#quant-backtest)
- [Strategy Backtest (JoinQuant-style)](#strategy-backtest-joinquant-style)
- [Demo Portfolio](#demo-portfolio)
- [FAQ](#faq)
- [Project Structure](#project-structure)
- [Tech Stack](#tech-stack)
- [Privacy](#privacy)
- [Disclaimer](#disclaimer)

## Screenshots

The market data and backtest results in the screenshots below are examples only. Actual data depends on your local sync results.

### Market Overview

CSI 1000 trend, comparison with CSI 300 / CSI 500, and capital flows of style ETFs.

![Market Overview](docs/screenshots/01-home.png)

### Small-Cap Anomalies

Screens small-cap stocks and shows model-predicted anomaly candidates with details.

![Small-Cap Anomalies](docs/screenshots/02-smallcap.png)

### Factor Checkup

Technical checkup for each candidate stock (trend, volatility, overbought/oversold, volume-price, etc.), plus an optional AI-generated summary.

![Factor Checkup](docs/screenshots/03-factor.png)

### Quant Backtest

Displays backtest results and equity curves for small-cap strategies under different rules and months.

![Quant Backtest](docs/screenshots/04-backtest.png)

### Strategy Backtest (JoinQuant-style)

Write a Python strategy on the left, click Run, and see return metrics, equity curve, drawdown, trade details, and logs on the right.

![Strategy Backtest](docs/screenshots/05-strategy.png)

### Mobile View

The pages are responsive for narrow phone screens. You can open the dashboard in a phone browser on the same Wi-Fi network.

<img src="docs/screenshots/06-mobile.png" width="280" alt="Mobile view" />

## What It Can Do

- **View market data**: CSI 1000 daily K-line, overlaid with CSI 300 and CSI 500, plus style ETF capital flows.
- **View market temperature**: sentiment indicators, national team ETF holdings, China / US bubble indicators, and global interest rates and inflation.
- **Find small-cap opportunities**: small-cap anomaly universe and candidate stock details.
- **Run checkups**: seven-dimension technical scan for candidate stocks, with optional LLM-generated AI review.
- **Review backtests**: aggregated backtest results for small-cap anomaly strategies.
- **Write and backtest strategies**: write Python strategies in the browser and backtest them on local market data.
- **Track a demo portfolio**: a local demo portfolio table that you can edit and save.

## Pages

| Page | URL | What it shows |
|------|-----|---------------|
| Market | `/` | CSI 1000 daily K-line, moving averages, style ETF capital flows |
| Sentiment | `/sentiment.html` | Limit-up/down, turnover, margin trading and other sentiment indicators |
| National Team | `/national.html` | National team ETF holdings changes |
| Global Indices | `/global.html` | CSI 1000 / CSI 300 / CSI 500 / Hang Seng / Nasdaq |
| Bubble | `/bubble.html` | China / US bubble indicators |
| Rates & Inflation | `/macro.html` | Global macro interest rate and inflation indicators |
| Small-Cap Anomalies | `/smallcap.html` | Small-cap anomaly universe and candidate signals |
| Factor Checkup | `/factor.html` | Seven-dimension technical checkup + AI review |
| Quant Backtest | `/backtest.html` | Multi-scheme backtest comparison for small-cap anomaly strategies |
| Strategy Backtest | `/strategy.html` | JoinQuant-style Python editor and local backtester |
| Portfolio | `/portfolio.html` | Multi-channel demo portfolio (local JSON, editable) |

## Getting Started

Requirements: Python 3.7 or newer (the Factor Checkup page requires Python 3.10+; see below).

1. Install dependencies:

```bash
python -m pip install -r backend/requirements.txt
```

2. Start the server:

```bash
python backend/app.py
```

On Windows, you can also double-click `start.bat`.

3. Open in a browser:

- Home: <http://127.0.0.1:8765/>
- Strategy Backtest: <http://127.0.0.1:8765/strategy.html>

> Do not open the HTML files directly with `file://`. Access them through the local server above.

### Access from a Phone

The server listens on all local interfaces (`0.0.0.0`). Connect your phone to the same Wi-Fi network, then open the LAN address printed in the startup log in your phone browser (similar to `http://<computer-LAN-IP>:8765/`).

- On first startup, Windows Firewall may prompt you. Select "Private network" and allow access.
- If the phone cannot connect, check whether Windows Firewall allows Python or port 8765.
- The pages are responsive for narrow screens: the top navigation scrolls horizontally, charts resize automatically, and wide tables scroll horizontally.

## Where the Data Comes From

There is a **Sync Data** button in the top-right corner of each page. Click it to update the entire dashboard.

Syncing updates market daily data, style capital flows, sentiment, national team, global indices, bubble, rates & inflation, small-cap anomalies, and factor checkups. If an individual data source fails, other modules are unaffected and keep their previous data.

The server syncs once on startup, then checks for new data every hour. While syncing, the button shows "Syncing..." and switching pages does not interrupt the sync.

> Some data sources require Futu OpenD to be running locally (default address `127.0.0.1:11111`). If OpenD is not running, modules that depend on it will report failure, while other data can still be updated and viewed normally.

You can also update individual modules with scripts:

```bash
python backend/fetch_csi2000.py      # Index daily K-line -> backend/data/SH.000852_daily.csv
python backend/fetch_style_flow.py   # Style ETF capital flows -> backend/data/style_etf_flow_daily.csv
```

Style capital flows use five ETFs as proxies for different market-cap styles:

| Style | ETF |
|-------|-----|
| Large cap | `SH.510300` |
| Mid cap | `SH.510500` |
| Small cap | `SH.512100` |
| Micro cap | `SZ.159902` |
| STAR Market | `SH.588000` |

The page supports switching between **1 day / 5 days / 1 month (20 days) / half a year (120 days)** to view total capital flows (in 100 million CNY). Note that these are not constituent-stock aggregates.

## Factor Checkup

Page: <http://127.0.0.1:8765/factor.html>

Runs a technical checkup for each stock in the Small-Cap Anomalies candidate pool. By default it incrementally fetches the latest forward-adjusted daily K-line data. **No LLM is called.** The calculation kernel is vendored from the open-source project [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis).

The checkup covers seven dimensions: trend structure, volatility contraction, trend strength, overbought/oversold, volume-price relationship, position risk, and volatility range. It also provides a trend score (0-100), support/resistance levels, candlestick patterns, and indicator snapshots including BOLL / ATR / VCP / KDJ / ADX / OBV / MFI / ROC / Sharpe.

### Prepare the Third-Party Kernel

The third-party kernel `vendor/` is not included in this repository. Clone it to `vendor/daily_stock_analysis` one level above the dashboard directory:

```bash
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git ../vendor/daily_stock_analysis
```

### Why Python 3.10+ Is Required

The kernel used by Factor Checkup depends on `pydantic v2`, so it **must run on Python 3.10 or newer** and cannot use the dashboard's default Python 3.7. The program automatically looks for an available Python 3.10+ interpreter, or you can specify one manually:

```bash
set FACTOR_PYTHON=C:\path\to\python.exe
```

### Generate Checkup Data

```bash
# Run inside the backend directory with Python 3.10+
python fetch_factor_panel.py                # Top 20 candidates by default (refreshes latest daily K-line)
python fetch_factor_panel.py --top 5        # Check only the top 5
python fetch_factor_panel.py --no-refresh   # Use local cache only, no network
```

The result is saved to `backend/data/factor_panel.json`. Before running it, `smallcap_anomaly_panel.json` and `smallcap_kline_cache.json` must already exist (running `fetch_smallcap_anomaly.py` generates them).

### AI Review

Click the **AI Review** button in the top-right corner of the Factor Checkup page to generate an LLM summary for the current candidate pool (overall review / key focus / main risks / action rhythm). The result is shown in a dialog and can be copied.

On first use, click **AI Config** in the page header (or "API Config" in the dialog), fill in **Base URL / Model / API Key**, and save. The configuration is saved to `backend/ai_config.json` (ignored by `.gitignore`, never uploaded to GitHub). You can also create the file manually:

```json
{
  "base_url": "https://api.deepseek.com/v1",
  "api_key": "sk-...",
  "model": "deepseek-chat"
}
```

`base_url` supports any endpoint compatible with `/chat/completions`, such as Qwen, Kimi, OpenAI, etc. The page never displays the full API key, only the last few characters. When editing the config, leaving the API key blank keeps the existing value. AI reviews are cached in `backend/data/factor_ai_review.json` (also ignored by `.gitignore`).

## Quant Backtest

Page: <http://127.0.0.1:8765/backtest.html>

This page aggregates locally generated backtest results for small-cap anomaly strategies (API `GET /api/backtest`; not included in automatic sync; rerun the scripts and refresh the page to see updates).

| Module | Data file | Script |
|--------|-----------|--------|
| October live test · Six rule comparison (equity curve / trade list) | `smallcap_backtest_202610.json` | `backtest_smallcap_strategy.py` |
| Monthly rolling out-of-sample (2026-03 ~ 2026-10) | `smallcap_backtest_monthly.json` | `backtest_smallcap_monthly.py` |
| Small-cap regime gate · Absolute temperature grid (15 months) | `smallcap_regime_grid.json` | `backtest_regime_grid.py` |
| Small-cap regime gate · Relative percentile (15 months) | `smallcap_regime_relative.json` | `backtest_regime_relative.py` |
| Cross-market moving average timing (Buy & Hold / MA60 / MA200) | `research_strategy_clean.json` | `research_strategy_clean.py` |

- The CSI 1000 benchmark curve is generated from `SH.000852_daily.csv` using the same convention as strategy equity (initial capital 100,000 CNY).
- Backtest scripts are time-consuming (monthly model training), so they do not run during Sync Data. If a JSON file is missing, the page shows a hint for that module.
- Fee and fill assumptions: commission 0.025% (minimum 5 CNY), stamp tax 0.05% on sell, transfer fee 0.001% on both sides, slippage 0.05% on both sides; T+1; cannot buy on one-word limit-up, cannot sell on limit-down.

## Strategy Backtest (JoinQuant-style)

Page: <http://127.0.0.1:8765/strategy.html>

Write Python strategies directly in the browser and backtest them on local market data. Callbacks and order APIs follow JoinQuant conventions with some simplifications. The backend is implemented in `backend/strategy_engine.py` and `backend/strategy_runner.py`; each run launches a separate subprocess with a 120-second timeout.

- **Layout**: the left side is a code editor (line numbers, Tab indentation, Ctrl+Enter to run, drafts saved in browser localStorage); the right side shows return metrics, equity / drawdown curves, trade details / ending positions / run logs. Four built-in templates: "MA Timing", "Small-Cap Momentum Rotation", "Small-Cap Reversal", and "Blank Template".
- **APIs**: `POST /api/strategy/run` submits code, start/end dates, initial capital, and benchmark, then returns the backtest result; `GET /api/strategy/runs` returns the last 12 runs and local data summary. Run history is stored in `backend/data/strategy_runs.json` (local file, ignored by `.gitignore`).
- **Data scope**: local daily K-line data in `smallcap_kline_cache.json` (from around 2024-09) is used as the tradable universe; benchmark options are local index CSVs: CSI 1000 / CSI 300 / CSI 500 / Hang Seng / Nasdaq (indices are benchmarks only and cannot be traded directly).
- **Callbacks**: `initialize(context)`, `before_trading_start(context)`, `handle_data(context, data)` (called after each trading day's close; `data[code]` is the daily bar), `after_trading_end(context)`.
- **Order functions**: `order`, `order_value`, `order_target`, `order_target_value`, `order_target_percent`. Orders placed after close fill at the next trading day's open (with 0.05% slippage), so `handle_data` can only see data up to the current day — no look-ahead bias.
- **Data APIs**: `attribute_history(code, count, fields=...)`, `get_history(count, '1d', field, security_list)`, `get_price(...)`, `get_all_securities()`, `set_benchmark(index)`. Stock codes support `600399.XSHG`, `SH.600399`, and `sh600399`.
- **Trading rules**: 100-share lots, T+1, no fill on one-word limit-up/down, no fill when suspended; commission 0.025% (minimum 5 CNY), stamp tax 0.05% on sell, transfer fee 0.001% on both sides, slippage 0.05% on both sides. Dividends/splits, IPO delisting are not handled; limit-up/down is approximated at 10%.
- **Security note**: strategy code runs directly in a local Python subprocess, not in a sandbox. Only run code you trust.

## Demo Portfolio

The portfolio page reads `backend/data/portfolio_demo.json`, which contains demo data, not real holdings. You can edit the file and refresh the page, or edit in the page and click "Save Portfolio".

Main fields: summary `total_assets` / `total_return_pct` / `day_pnl`, etc.; each position has `name` / `code` / `channel` / `qty` / `cost` / `price`.

## FAQ

**Q: Why does the page show "Sync failed" or some data is not updated?**
A: The most common reason is that Futu OpenD is not running locally, so data sources that depend on it fail. Other data sources continue to update, and the page keeps previous data. Start OpenD and click Sync Data again.

**Q: Why does Factor Checkup say Python 3.10+ is required?**
A: The third-party kernel used by Factor Checkup depends on newer Python features. The dashboard itself runs on Python 3.7, but Factor Checkup needs a separate Python 3.10+ interpreter (set the `FACTOR_PYTHON` environment variable).

**Q: Will my API key or backtest history be uploaded?**
A: No. `backend/ai_config.json`, `backend/data/factor_ai_review.json`, and `backend/data/strategy_runs.json` are all listed in `.gitignore` and will not be committed.

**Q: Why are `vendor/`, `Kronos/`, etc. missing from the repo?**
A: They are large or third-party code. Download or generate them yourself as described above to keep the repository small.

**Q: Can I open the HTML files directly?**
A: No. The pages need to call local APIs. Start `python backend/app.py` and open `http://127.0.0.1:8765/`.

## Project Structure

```text
quant-dashboard/
├─ backend/
│  ├─ app.py                 FastAPI server and endpoints
│  ├─ fetch_*.py             Data fetching scripts for each module
│  ├─ backtest_*.py          Small-cap strategy backtest scripts
│  ├─ research_*.py          Factor / timing research scripts
│  ├─ strategy_engine.py     Simplified JoinQuant-style backtest engine
│  ├─ strategy_runner.py     Strategy subprocess runner
│  ├─ requirements.txt
│  └─ data/                  Local CSV / JSON data
├─ frontend/
│  ├─ *.html                 11 pages
│  ├─ css/dashboard.css      Shared dashboard styles
│  └─ js/*.js                Page logic, ECharts charts, mobile adaptation
├─ docs/screenshots/         Screenshots used in README
├─ README.md                 Chinese README
├─ README.en.md              English README
└─ start.bat                 One-click start for Windows
```

## Tech Stack

- Backend: Python + FastAPI + Uvicorn; data scripts use pandas / numpy / requests
- Frontend: HTML5 + CSS3 + vanilla JavaScript + ECharts (bundled locally, no build step)
- Data: local CSV / JSON files; some data sources optionally connect to local Futu OpenD

## Privacy

The following files stay local only and are excluded by `.gitignore`:

- `backend/ai_config.json`: AI API configuration (contains API key)
- `backend/data/factor_ai_review.json`: cached AI review
- `backend/data/strategy_runs.json`: personal strategy backtest history
- `backend/Kronos/`, `backend/data/factor_research/`: large model weights and research caches

## Disclaimer

This project is for personal learning, research, and local data display only. All market data, backtests, and AI outputs are based on historical data or simulated assumptions and do not constitute investment advice. Any consequences of using this project are the responsibility of the user.
