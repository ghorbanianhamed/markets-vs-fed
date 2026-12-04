# Markets vs the Fed — S&P 500, Gold, Bitcoin, Oil & the Fed funds rate (1984–today)

![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=flat&logo=javascript&logoColor=black) ![D3.js](https://img.shields.io/badge/D3.js-F9A03C?style=flat&logo=d3dotjs&logoColor=white) ![HTML5](https://img.shields.io/badge/HTML5-E34F26?style=flat&logo=html5&logoColor=white) ![CSS3](https://img.shields.io/badge/CSS3-1572B6?style=flat&logo=css3&logoColor=white) ![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white) ![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-2088FF?style=flat&logo=githubactions&logoColor=white) ![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-222222?style=flat&logo=githubpages&logoColor=white) ![Google Sheets](https://img.shields.io/badge/Google%20Sheets-34A853?style=flat&logo=googlesheets&logoColor=white) ![Google Drive](https://img.shields.io/badge/Google%20Drive-4285F4?style=flat&logo=googledrive&logoColor=white)
![FRED API integration](https://img.shields.io/badge/FRED-API%20integration-1f4e79?style=flat) ![Yahoo Finance market data](https://img.shields.io/badge/Yahoo%20Finance-market%20data-6001D2?style=flat) ![Live prices Coinbase · gold-api](https://img.shields.io/badge/Live%20prices-Coinbase%20%C2%B7%20gold--api-0f766e?style=flat) ![ETL automated data pipeline](https://img.shields.io/badge/ETL-automated%20data%20pipeline-374151?style=flat) ![Data visualization interactive charts](https://img.shields.io/badge/Data%20visualization-interactive%20charts-b45309?style=flat)
![Financial analysis & reporting](https://img.shields.io/badge/Financial-analysis%20%26%20reporting-0f766e?style=flat) ![Macroeconomics interest rates vs markets](https://img.shields.io/badge/Macroeconomics-interest%20rates%20vs%20markets-7c3aed?style=flat) ![Time series monthly & yearly](https://img.shields.io/badge/Time%20series-monthly%20%26%20yearly-2563eb?style=flat) ![Technical analysis candlestick charts](https://img.shields.io/badge/Technical%20analysis-candlestick%20charts-15803d?style=flat) ![Asset comparison growth of $100](https://img.shields.io/badge/Asset%20comparison-growth%20of%20%24100-c2410c?style=flat) ![Dashboard responsive design](https://img.shields.io/badge/Dashboard-responsive%20design-9333ea?style=flat)

An interactive dashboard comparing the S&P 500, gold, Bitcoin, US crude oil (WTI) and the US Federal funds rate since January 1984.

<h3><a href="https://ghorbanianhamed.github.io/markets-vs-fed/"><img src="apple-touch-icon.png" width="32" height="32" align="absmiddle" alt="Markets vs the Fed icon"></a>&nbsp; Live dashboard: <a href="https://ghorbanianhamed.github.io/markets-vs-fed/">ghorbanianhamed.github.io/markets-vs-fed</a></h3>

## What it shows

- **Headline & KPI cards** — latest value of each series, change vs a year earlier, and what $100 invested at the start is worth today.
- **One combined chart** — all five series together:
  - Monthly ↔ Yearly
  - Growth of $100 ↔ Price
  - From / To year range
  - Toggle each series on or off
  - Hover for exact values
  - Assets use a logarithmic left axis; the Fed rate (dashed) uses the right axis.
- **Candles view** — pick *Candles* and an asset to see monthly or yearly candlesticks (open, high, low, close from Yahoo Finance; gold and oil use futures prices), with the Fed rate on the right axis.
- **Year-by-year table** — year-end values, annual % returns and the average Fed rate.

## Files

| Path | What it is |
|---|---|
| `index.html` | The dashboard (plain HTML + [d3](https://d3js.org) v7, no build step). |
| `data/markets_monthly.csv` | Monthly data: `date, sp500, gold, bitcoin, oil, fed_rate`. |
| `sheets/build_sheet.py` | Builds (S&P 500, gold, Bitcoin and Fed rate only) a Google-Sheets-ready workbook (`markets.xlsx`) with live `GOOGLEFINANCE` / `IMPORTDATA` formulas, a Monthly/Yearly dropdown and a dual-axis chart. Requires `openpyxl`. Upload to Google Drive and open with Google Sheets. |

## Live updates — the current month is "open"

- **The current month is live.** Its point on the chart (pulsing dot) shows the latest prices, month to date.
  - **Bitcoin and gold:** fetched in your browser every minute (Coinbase with CoinGecko as backup, and gold-api.com).
  - **S&P 500 and oil:** updated every hour by [`.github/workflows/update-data.yml`](.github/workflows/update-data.yml), which runs [`scripts/update_data.py`](scripts/update_data.py) using Yahoo Finance quotes. Oil's live value is the WTI front-month futures price.
  - The page reloads the data file every 10 minutes.
- **When the month ends, it closes** like every earlier month. The next hourly run replaces the live value with the final one from FRED (`SP500`, `CBBTCUSD`, `DCOILWTICO`, `FEDFUNDS`) and the gold dataset: the month-end close for the S&P 500 and Bitcoin, and the monthly average for gold, oil and the Fed rate.
- Run the updater any time: **Actions** tab → *Update market data* → *Run workflow*.

## Data sources & notes

| Series | Source | Definition |
|---|---|---|
| S&P 500 | Google Finance `INDEXSP:.INX` | Last daily close of each month |
| Gold | [datasets/gold-prices](https://github.com/datasets/gold-prices) | Monthly **average** price, USD per troy ounce |
| Bitcoin | Google Finance `CURRENCY:BTCUSD` | Last daily price of each month (history starts May 2016) |
| Oil (WTI) | [datasets/oil-prices](https://github.com/datasets/oil-prices) (US EIA) | Monthly **average** WTI crude price, USD per barrel (from Jan 1986) |
| Fed funds rate | FRED `FEDFUNDS` | Effective federal funds rate, monthly average (%) |

- The current month's values are month-to-date (gold: live spot price until the monthly average is published).
- Yearly view uses each year's last month for prices and the yearly average for the Fed rate.

## Run locally

```bash
python3 -m http.server 8000
# then open http://localhost:8000
```

(Opening `index.html` directly from disk won't load the CSV in most browsers; use a local server.)

## Publish with GitHub Pages

Settings → Pages → *Deploy from a branch* → `main` / root. The dashboard will be at `https://<your-user>.github.io/markets-vs-fed/`.


*Not financial advice.*
