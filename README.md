# Markets vs the Fed — S&P 500, Gold, Bitcoin, Oil, Home Depot, Toronto Homes, Interest Rates, Inflation, GDP & Jobs (1984–today)

![Financial analysis & reporting](https://img.shields.io/badge/Financial-analysis%20%26%20reporting-0f766e?style=flat) ![Data visualization interactive charts](https://img.shields.io/badge/Data%20visualization-interactive%20charts-b45309?style=flat) ![Macroeconomics interest rates vs markets](https://img.shields.io/badge/Macroeconomics-interest%20rates%20vs%20markets-7c3aed?style=flat) ![Time series monthly & yearly](https://img.shields.io/badge/Time%20series-monthly%20%26%20yearly-2563eb?style=flat) ![Technical analysis candlestick charts](https://img.shields.io/badge/Technical%20analysis-candlestick%20charts-15803d?style=flat) ![Asset comparison growth of $100](https://img.shields.io/badge/Asset%20comparison-growth%20of%20%24100-c2410c?style=flat) ![ETL automated data pipeline](https://img.shields.io/badge/ETL-automated%20data%20pipeline-374151?style=flat)

An interactive dashboard comparing the S&P 500, gold, Bitcoin, US crude oil (WTI), Home Depot stock (HD), the average home price in Toronto, the US Federal funds rate, the 10-year Treasury yield, US inflation, US GDP growth and the US unemployment rate and Canada's inflation since January 1984.

<h3><a href="https://ghorbanianhamed.github.io/markets-vs-fed/"><img src="apple-touch-icon.png" width="32" height="32" align="absmiddle" alt="Markets vs the Fed icon"></a>&nbsp; Live dashboard: <a href="https://ghorbanianhamed.github.io/markets-vs-fed/">ghorbanianhamed.github.io/markets-vs-fed</a></h3>

## What it shows

- **Headline & KPI cards** — latest value of each series, change vs a year earlier, and what $100 invested at the start is worth today.
- **One combined chart** — all seven series together:
  - Monthly ↔ Yearly
  - Growth of $100 ↔ Price
  - From / To year range
  - Toggle each series on or off
  - Hover for exact values
  - Assets use a logarithmic left axis; the Fed rate (dashed) uses the right axis.
- **Candles view** — pick *Candles* and an asset to see monthly or yearly candlesticks (open, high, low, close from Yahoo Finance; gold and oil use futures prices), with the Fed rate on the right axis.
- **Compound growth calculator** — under the main chart: enter an amount and a start and end year to see what it grew to in each asset, the profit, the total % and the compound yearly return, compared with cash earning the Fed rate and with inflation
- **Year-by-year table** — year-end values, annual % returns and the average Fed rate.

## Files

| Path | What it is |
|---|---|
| `index.html` | The dashboard (plain HTML + [d3](https://d3js.org) v7, no build step). |
| `data/markets_monthly.csv` | Monthly data: `date, sp500, gold, bitcoin, oil, fed_rate, treasury_10y, inflation, toronto_home, gdp_growth, unemployment, home_depot, fed_target_lo, fed_target_hi, canada_inflation`. |
| `sheets/build_sheet.py` | Builds (S&P 500, gold, Bitcoin and Fed rate only) a Google-Sheets-ready workbook (`markets.xlsx`) with live `GOOGLEFINANCE` / `IMPORTDATA` formulas, a Monthly/Yearly dropdown and a dual-axis chart. Requires `openpyxl`. Upload to Google Drive and open with Google Sheets. |

## Live updates — the current month is "open"

- **The current month is live.** Its point on the chart (pulsing dot) shows the latest prices, month to date.
  - **Bitcoin and gold:** fetched in your browser every minute (Coinbase with CoinGecko as backup, and gold-api.com).
  - **S&P 500 and oil:** updated every hour by [`.github/workflows/update-data.yml`](.github/workflows/update-data.yml), which runs [`scripts/update_data.py`](scripts/update_data.py) using Yahoo Finance quotes. Oil's live value is the WTI front-month futures price.
  - The page reloads the data file every 10 minutes.
- **When the month ends, it closes** like every earlier month. The next hourly run replaces the live value with the final one from FRED (`SP500`, `CBBTCUSD`, `DCOILWTICO`, `FEDFUNDS`) and the gold dataset: the month-end close for the S&P 500 and Bitcoin, and the monthly average for gold, oil and the Fed rate.
- **Toronto home prices** come once a month: TRREB publishes each month's report early the next month, and the hourly run adds it as soon as it is out (it reads the "All TRREB Areas" average from the report PDF).
- Run the updater any time: **Actions** tab → *Update market data* → *Run workflow*.

## Data sources & notes

| Series | Source | Definition |
|---|---|---|
| S&P 500 | Google Finance `INDEXSP:.INX` | Last daily close of each month |
| Gold | [datasets/gold-prices](https://github.com/datasets/gold-prices) | Monthly **average** price, USD per troy ounce |
| Bitcoin | Google Finance `CURRENCY:BTCUSD` | Last daily price of each month (history starts May 2016) |
| Oil (WTI) | [datasets/oil-prices](https://github.com/datasets/oil-prices) (US EIA) | Monthly **average** WTI crude price, USD per barrel (from Jan 1986) |
| Home Depot (HD) | Yahoo Finance `HD` | Month-end closing share price, USD, split-adjusted (dividends not included), from Jan 1985; current month live (hourly) |
| Toronto home price | [TRREB Market Watch](https://trreb.ca/market-data/market-watch/) | MLS® average selling price of all home types (detached, semi, townhouse, condo) in the Greater Toronto Area, **Canadian dollars**. Monthly from January 1996; checked against TRREB's published yearly averages. Yearly view shows the yearly average. |
| 10-year Treasury yield | FRED `GS10`, `DGS10`; Yahoo `^TNX` | Monthly average yield (%) for past months; the current month shows the latest yield (live CBOE `^TNX` quote, or the latest daily `DGS10`) |
| US inflation | FRED `CPIAUCNS` (BLS CPI-U) | % change in consumer prices vs the same month a year earlier. October 2025 was never published (US government shutdown), so October 2026 has no year-on-year figure. |
| Canada inflation | [Statistics Canada](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401) table 18-10-0004-01 (vector v41690973) | % change in Canada's all-items CPI vs the same month a year earlier. Published around the third week of the next month. |
| US GDP growth | FRED `GDPC1` (BEA real GDP) | % change in inflation-adjusted GDP vs the same quarter a year earlier. Quarterly: each quarter's value is shown on its three months, and a quarter appears about a month after it ends. |
| US unemployment | FRED `UNRATE` (BLS) | Unemployment rate (%), monthly. October 2025 was never published (US government shutdown). |
| Fed funds rate | FRED `FEDFUNDS`, `DFF`, `DFEDTARL`, `DFEDTARU` | The card shows the **target range** set by the Fed (e.g. 4.00–4.25%) and the **effective rate** (what banks actually pay, usually a little below the top of the range). The chart line is the effective rate: monthly average for past months, latest daily value (`DFF`, published the next business day) for the current month. |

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
