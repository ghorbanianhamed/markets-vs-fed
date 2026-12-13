"""Refresh data/markets_monthly.csv (from 1984) with the latest market data.

Run by .github/workflows/update-data.yml every few hours (free on public repos).
Only recent months are rewritten; older history in the CSV is kept as is.
Each source is optional: if one fails, its column keeps its previous values.

  S&P 500   FRED SP500        last close of each month
  Bitcoin   FRED CBBTCUSD     last daily price of each month (Coinbase)
  Oil (WTI) FRED DCOILWTICO   monthly average of daily prices, $/barrel
  Fed target FRED DFEDTARL / DFEDTARU (target range set by the FOMC, last value of each month; DFEDTAR before Dec 2008)
  Fed rate  FRED FEDFUNDS     monthly; past months = monthly average; current month = latest daily DFF
  Gold      datasets/gold-prices monthly average; current month = spot (gold-api.com)
  10-yr     FRED GS10 (monthly average); current month = average of daily DGS10 so far
  Inflation FRED CPIAUCNS, % change from the same month a year earlier (CPI-U, all items)
  Home Depot Yahoo Finance HD, month-end close (split-adjusted, no dividends); current month live
  GDP       FRED GDPC1 (real GDP, quarterly), % change from the same quarter a year earlier;
            each quarter's value is written to its three months
  Jobless   FRED UNRATE, unemployment rate (%), monthly
  Canada CPI Statistics Canada table 18-10-0004-01 (vector v41690973, all-items CPI),
            % change from the same month a year earlier
  Fallbacks  if FRED fails: BLS API for US CPI and unemployment; Yahoo ^TNX for the 10-year yield
  Toronto   TRREB Market Watch (monthly PDF), average price of all home types sold in the
            Greater Toronto Area, CAD. Filled once TRREB publishes, early the next month.

The CURRENT month is "open": it shows the latest live price (Yahoo Finance quotes
for S&P 500, WTI oil futures and Bitcoin; gold-api.com spot for gold). When the
month ends, the next run replaces it with the final value from the sources above
(month-end close, or monthly average for gold, oil and the Fed rate), so it
"closes" like every earlier month.
"""
import csv
import datetime as dt
import io
import json
import re
import subprocess
import tempfile
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "markets_monthly.csv"
OHLC_PATH = CSV_PATH.parent / "markets_ohlc.csv"
START_YEAR = 1984
OHLC_SYMBOLS = {"sp500": "^GSPC", "gold": "GC=F", "bitcoin": "BTC-USD", "oil": "CL=F", "home_depot": "HD"}
COLS = ["date", "sp500", "gold", "bitcoin", "oil", "fed_rate", "treasury_10y", "inflation", "toronto_home", "gdp_growth", "unemployment", "home_depot", "fed_target_lo", "fed_target_hi", "canada_inflation"]
RATE_COLS = {"fed_rate", "treasury_10y", "inflation", "gdp_growth", "unemployment", "fed_target_lo", "fed_target_hi", "canada_inflation"}
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}&cosd={}"
GOLD_MONTHLY = "https://raw.githubusercontent.com/datasets/gold-prices/main/data/monthly.csv"
NYFED_EFFR = "https://markets.newyorkfed.org/api/rates/unsecured/effr/last/1.json"
STATCAN = ("https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorByReferencePeriodRange"
           "?vectorIds=%2241690973%22&startRefPeriod={}&endReferencePeriod={}")
BLS = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
GOLD_SPOT = "https://api.gold-api.com/price/XAU"
TRREB_PDF = "https://trreb.ca/wp-content/files/market-stats/market-watch/mw{:02d}{:02d}.pdf"
TRREB_ROW = re.compile(r"(?:All TR?R?EB Areas|Grand Total|TR?R?EB Total)\s+([\d,]+)\s+\$([\d,]+)\s+\$([\d,]+)", re.I)


def get(url, raw=False, data=None):
    # FRED stalls requests that look like a browser but are not one; a plain client name works.
    ua = "curl/8.5.0" if "stlouisfed.org" in url else "Mozilla/5.0 (markets-vs-fed updater)"
    headers = {"User-Agent": ua}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, headers=headers, data=data)
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    return data if raw else data.decode("utf-8")


def trreb_average(y, m):
    """Average price of all homes sold in the GTA in month y-m, from TRREB's Market Watch PDF.

    Takes the first region-wide total row (sales, dollar volume, average price) whose
    dollar volume / sales matches the average: the month's figure, not year-to-date.
    Newer reports have a summary table, read first.
    """
    pdf = get(TRREB_PDF.format(y % 100, m), raw=True)
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(pdf)
        f.flush()
        text = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True, check=True).stdout
    return trreb_parse(text)


def trreb_parse(text):
    # Newer reports: summary table "Average Price ... $total" (all home types, last column).
    # The first such row is the month; the second is year-to-date. A "-" total means no total.
    for line in text.splitlines():
        if line.strip().startswith("Average Price ($)"):
            g = re.search(r"\$([\d,]{6,})\s*$", line)
            if len(re.findall(r"\$[\d,]{6,}", line)) >= 8 and g:
                return int(g.group(1).replace(",", ""))
            break
    for g in TRREB_ROW.finditer(text):
        sales, volume, avg = (int(x.replace(",", "")) for x in g.groups())
        if 0 < sales < 25000 and abs(volume / sales - avg) <= max(2, avg * 0.001):
            return avg
    raise ValueError("no total row found")


def series(text):
    """Parse a two-column CSV (date, value) into [(YYYY-MM-DD, float)], skipping blanks and '.'."""
    out = []
    rows = csv.reader(io.StringIO(text))
    next(rows, None)
    for row in rows:
        if len(row) < 2:
            continue
        try:
            out.append((row[0][:10], float(row[1])))
        except ValueError:
            pass
    return out


def yahoo(symbol):
    """Latest price for a Yahoo Finance symbol, e.g. ^GSPC, CL=F, BTC-USD."""
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(symbol) + "?range=5d&interval=1d"
    meta = json.loads(get(url))["chart"]["result"][0]["meta"]
    return float(meta["regularMarketPrice"])


def yahoo_monthly(symbol):
    """Monthly open/high/low/close bars since 2000 for a Yahoo Finance symbol."""
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(symbol)
           + f"?period1={int(dt.datetime(START_YEAR, 1, 1, tzinfo=dt.timezone.utc).timestamp())}&period2={int(time.time())}&interval=1mo")
    res = json.loads(get(url))["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    bars = {}
    for i, ts in enumerate(res.get("timestamp") or []):
        o, h, l, c = (q[k][i] for k in ("open", "high", "low", "close"))
        if None in (o, h, l, c):
            continue
        # Bars are stamped at local midnight on the 1st (04:00/05:00 UTC in New York, 00:00 for crypto).
        # Adding 12 hours lands safely inside the right day whatever the daylight-saving offset was.
        month = dt.datetime.fromtimestamp(ts + 12 * 3600, dt.timezone.utc).strftime("%Y-%m")
        bars[month] = (o, h, l, c)  # a later bar for the same month wins
    return bars


def update_ohlc():
    """Write data/markets_ohlc.csv (month, series, open, high, low, close).
    A series that fails to download keeps its previous rows."""
    old = {}
    if OHLC_PATH.exists():
        for r in csv.DictReader(open(OHLC_PATH, newline="")):
            old.setdefault(r["series"], []).append(r)
    out = []
    for series, symbol in OHLC_SYMBOLS.items():
        try:
            bars = yahoo_monthly(symbol)
            if not bars:
                raise ValueError("no bars")
            for month in sorted(bars):
                o, h, l, c = bars[month]
                out.append({"month": month, "series": series, "open": f"{o:.4f}", "high": f"{h:.4f}",
                            "low": f"{l:.4f}", "close": f"{c:.4f}"})
            print(f"{symbol} monthly bars: {len(bars)}")
        except Exception as e:
            print(f"{symbol} monthly bars: skipped ({e})", file=sys.stderr)
            out.extend(old.get(series, []))
    if out:
        with open(OHLC_PATH, "w", newline="") as f:
            w = csv.DictWriter(f, ["month", "series", "open", "high", "low", "close"], lineterminator="\n")
            w.writeheader()
            w.writerows(out)
        print("wrote", OHLC_PATH)


def backfill(rows):
    """Fill EMPTY cells for the long history (from START_YEAR); existing values are never changed.
    S&P 500 month-end close: Yahoo ^GSPC monthly bars. Fed rate: FRED FEDFUNDS.
    Oil: FRED WTISPLC (monthly average WTI spot). Gold: datasets/gold-prices monthly."""
    since = f"{START_YEAR}-01-01"
    sources = {}
    def attempt(col, fn):
        try:
            sources[col] = fn()
            print(f"backfill {col}: {len(sources[col])} months")
        except Exception as e:
            print(f"backfill {col}: skipped ({e})", file=sys.stderr)
    needs = lambda col: any(r.get(col, "") == "" for k, r in rows.items() if k < "2000-01")
    if needs("sp500"):
        attempt("sp500", lambda: {m: b[3] for m, b in yahoo_monthly("^GSPC").items()})
    if needs("fed_rate"):
        attempt("fed_rate", lambda: by_month(series(get(FRED.format("FEDFUNDS", since))), "mean"))
    if needs("oil"):
        attempt("oil", lambda: by_month(series(get(FRED.format("WTISPLC", since))), "mean"))
    if needs("treasury_10y"):
        attempt("treasury_10y", lambda: by_month(series(get(FRED.format("GS10", since))), "mean"))
    if needs("inflation"):
        attempt("inflation", lambda: cpi_yoy(series(get(FRED.format("CPIAUCNS", f"{START_YEAR - 1}-01-01")))))
    if needs("home_depot"):
        attempt("home_depot", lambda: {m: b[3] for m, b in yahoo_monthly("HD").items()})
    if needs("fed_target_hi"):
        def target(sid):
            old = by_month(series(get(FRED.format("DFEDTAR", since))), "last")  # single target until Dec 2008
            old.update(by_month(series(get(FRED.format(sid, "2008-12-01"))), "last"))
            return old
        attempt("fed_target_lo", lambda: target("DFEDTARL"))
        attempt("fed_target_hi", lambda: target("DFEDTARU"))
    if needs("canada_inflation"):
        attempt("canada_inflation", lambda: canada_cpi_yoy(f"{START_YEAR - 1}-01-01"))
    if needs("gdp_growth"):
        attempt("gdp_growth", lambda: gdp_yoy(series(get(FRED.format("GDPC1", f"{START_YEAR - 1}-01-01")))))
    if needs("unemployment"):
        attempt("unemployment", lambda: by_month(series(get(FRED.format("UNRATE", since))), "mean"))
    if needs("gold"):
        attempt("gold", lambda: by_month(series(get(GOLD_MONTHLY)), "mean"))
    cur = dt.date.today().isoformat()[:7]
    for col, values in sources.items():
        for month, v in values.items():
            if month in rows and month < cur and rows[month].get(col, "") == "":
                rows[month][col] = f"{v:.2f}" if col in RATE_COLS else f"{v:.4f}".rstrip("0").rstrip(".")


def cpi_yoy(points):
    """{YYYY-MM: % change vs the same month a year earlier} from a monthly CPI index."""
    idx = by_month(points, "mean")
    out = {}
    for m, v in idx.items():
        prev = f"{int(m[:4]) - 1:04d}{m[4:]}"
        if prev in idx and idx[prev]:
            out[m] = (v / idx[prev] - 1) * 100
    return out


def gdp_yoy(points):
    """{YYYY-MM: % change in real GDP vs the same quarter a year earlier}, for all 3 months of each quarter."""
    q = {d[:7]: v for d, v in points}  # quarter start month, e.g. 2026-07
    out = {}
    for m, v in q.items():
        prev = f"{int(m[:4]) - 1:04d}{m[4:]}"
        if prev in q and q[prev]:
            y, mo = int(m[:4]), int(m[5:7])
            for i in range(3):
                out[f"{y:04d}-{mo + i:02d}"] = (v / q[prev] - 1) * 100
    return out


def canada_cpi_yoy(since):
    """{YYYY-MM: Canada CPI inflation, % vs a year earlier} from Statistics Canada."""
    end = dt.date.today().replace(day=1).isoformat()
    res = json.loads(get(STATCAN.format(since, end)))[0]["object"]["vectorDataPoint"]
    return cpi_yoy([(p["refPer"], float(p["value"])) for p in res if p.get("value") is not None])


def bls(series_id, first_year):
    """{YYYY-MM: value} for a BLS series (no key needed; used only if FRED fails)."""
    body = json.dumps({"seriesid": [series_id], "startyear": str(first_year), "endyear": str(dt.date.today().year)}).encode()
    res = json.loads(get(BLS, data=body))
    if res.get("status") != "REQUEST_SUCCEEDED":
        raise ValueError(res.get("message"))
    out = {}
    for p in res["Results"]["series"][0]["data"]:
        if p["period"].startswith("M") and p["period"] != "M13" and p["value"] not in ("-", ""):
            out[f"{p['year']}-{p['period'][1:]}"] = float(p["value"])
    return out


def by_month(points, how):
    groups = {}
    for d, v in points:
        groups.setdefault(d[:7], []).append(v)
    if how == "last":
        return {m: vs[-1] for m, vs in groups.items()}
    return {m: sum(vs) / len(vs) for m, vs in groups.items()}


def month_end(y, m):
    nxt = dt.date(y + (m == 12), m % 12 + 1, 1)
    return (nxt - dt.timedelta(days=1)).isoformat()


def main():
    today = dt.date.today()
    start = dt.date(today.year - 1, today.month, 1)
    rows = {r["date"][:7]: r for r in csv.DictReader(open(CSV_PATH, newline=""))}

    y, m = START_YEAR, 1
    while (y, m) <= (today.year, today.month):
        key = f"{y:04d}-{m:02d}"
        if key not in rows:
            rows[key] = {c: "" for c in COLS}
        rows[key]["date"] = month_end(y, m)
        y, m = (y + (m == 12), m % 12 + 1)

    updates = {}

    def fred(sid, how):
        try:
            updates_for = by_month(series(get(FRED.format(sid, start.isoformat()))), how)
            print(f"{sid}: {len(updates_for)} months")
            return updates_for
        except Exception as e:  # keep old values on any failure
            print(f"{sid}: skipped ({e})", file=sys.stderr)
            return {}

    updates["sp500"] = fred("SP500", "last")
    updates["bitcoin"] = fred("CBBTCUSD", "last")
    updates["oil"] = fred("DCOILWTICO", "mean")
    dff = fred("DFF", "last")
    fed = dict(dff)
    fed.update(fred("FEDFUNDS", "mean"))  # official monthly average wins for closed months
    cur_month = today.isoformat()[:7]
    if cur_month in dff:
        fed[cur_month] = dff[cur_month]  # open month: the latest exact daily rate, not an average
    updates["fed_rate"] = fed
    updates["fed_target_lo"] = fred("DFEDTARL", "last")
    updates["fed_target_hi"] = fred("DFEDTARU", "last")
    # The New York Fed publishes the effective rate and target range each morning, often
    # before FRED has it (and FRED can be slow): its latest day wins for the open month.
    try:
        x = json.loads(get(NYFED_EFFR))["refRates"][0]
        day, rate = x["effectiveDate"], float(x["percentRate"])
        lo, hi = float(x["targetRateFrom"]), float(x["targetRateTo"])
        if day[:7] == cur_month:
            updates["fed_rate"][cur_month] = rate
            updates["fed_target_lo"][cur_month] = lo
            updates["fed_target_hi"][cur_month] = hi
        print(f"NY Fed EFFR {day}: {rate} (target {lo}-{hi})")
    except Exception as e:
        print(f"NY Fed EFFR: skipped ({e})", file=sys.stderr)
    dgs10 = fred("DGS10", "last")
    t10 = dict(dgs10)
    t10.update(fred("GS10", "mean"))  # official monthly average for closed months
    if cur_month in dgs10:
        t10[cur_month] = dgs10[cur_month]  # open month: latest daily yield (live quote below wins)
    try:
        t10[cur_month] = yahoo("^TNX")  # CBOE 10-year yield index, in %
        print(f"^TNX live: {t10[cur_month]}")
    except Exception as e:
        print(f"^TNX live: skipped ({e})", file=sys.stderr)
    updates["treasury_10y"] = t10
    cpi_start = dt.date(start.year - 1, start.month, 1)
    keep = lambda d: {m: v for m, v in d.items() if m >= start.isoformat()[:7]}
    try:
        updates["inflation"] = keep(cpi_yoy(series(get(FRED.format("CPIAUCNS", cpi_start.isoformat())))))
        print(f"CPIAUCNS: {len(updates['inflation'])} months")
    except Exception as e:
        print(f"CPIAUCNS: skipped ({e}); trying BLS", file=sys.stderr)
        try:
            updates["inflation"] = keep(cpi_yoy(sorted((f"{m}-01", v) for m, v in bls("CUUR0000SA0", cpi_start.year).items())))
            print(f"BLS CPI: {len(updates['inflation'])} months")
        except Exception as e2:
            print(f"BLS CPI: skipped ({e2})", file=sys.stderr)
            updates["inflation"] = {}
    try:
        updates["canada_inflation"] = keep(canada_cpi_yoy(cpi_start.isoformat()))
        print(f"Canada CPI: {len(updates['canada_inflation'])} months")
    except Exception as e:
        print(f"Canada CPI: skipped ({e})", file=sys.stderr)
        updates["canada_inflation"] = {}

    try:
        gdp_start = dt.date(start.year - 2, 1, 1).isoformat()
        updates["gdp_growth"] = {m: v for m, v in gdp_yoy(series(get(FRED.format("GDPC1", gdp_start)))).items() if m >= start.isoformat()[:7]}
        print(f"GDPC1: {len(updates['gdp_growth'])} months")
    except Exception as e:
        print(f"GDPC1: skipped ({e})", file=sys.stderr)
        updates["gdp_growth"] = {}
    updates["unemployment"] = fred("UNRATE", "mean")
    if not updates["unemployment"]:
        try:
            updates["unemployment"] = {m: v for m, v in bls("LNS14000000", start.year).items() if m >= start.isoformat()[:7]}
            print(f"BLS unemployment: {len(updates['unemployment'])} months")
        except Exception as e:
            print(f"BLS unemployment: skipped ({e})", file=sys.stderr)
    try:
        updates["home_depot"] = {m: b[3] for m, b in yahoo_monthly("HD").items() if m >= start.isoformat()[:7]}
        print(f"HD: {len(updates['home_depot'])} months")
    except Exception as e:
        print(f"HD: skipped ({e})", file=sys.stderr)
        updates["home_depot"] = {}

    gold = {}
    try:
        gold = by_month(series(get(GOLD_MONTHLY)), "mean")
        gold = {k: v for k, v in gold.items() if k >= start.isoformat()[:7]}
        print(f"gold monthly: {len(gold)} months")
    except Exception as e:
        print(f"gold monthly: skipped ({e})", file=sys.stderr)
    try:
        spot = float(json.loads(get(GOLD_SPOT))["price"])
        cur = today.isoformat()[:7]
        if spot > 0 and cur not in gold:
            gold[cur] = spot
            print(f"gold spot: {spot}")
    except Exception as e:
        print(f"gold spot: skipped ({e})", file=sys.stderr)
    updates["gold"] = gold

    # Toronto: check the last few closed months that are still empty.
    toronto = {}
    y, m = today.year, today.month
    for _ in range(3):
        y, m = (y - (m == 1), (m - 2) % 12 + 1)
        key = f"{y:04d}-{m:02d}"
        if rows.get(key, {}).get("toronto_home"):
            continue
        try:
            toronto[key] = trreb_average(y, m)
            print(f"TRREB {key}: {toronto[key]}")
        except Exception as e:  # not published yet, or the layout changed
            print(f"TRREB {key}: skipped ({e})", file=sys.stderr)
    updates["toronto_home"] = toronto

    # Open (current) month: latest live quote wins over the partial-month value.
    cur = today.isoformat()[:7]
    for col, symbol in (("sp500", "^GSPC"), ("oil", "CL=F"), ("bitcoin", "BTC-USD"), ("home_depot", "HD")):
        try:
            price = yahoo(symbol)
            if price > 0:
                updates[col][cur] = price
                print(f"{symbol} live: {price}")
        except Exception as e:  # fall back to the latest daily value from FRED
            print(f"{symbol} live: skipped ({e})", file=sys.stderr)

    backfill(rows)

    for col, values in updates.items():
        for month, v in values.items():
            if month in rows:
                rows[month][col] = f"{v:.4f}".rstrip("0").rstrip(".") if col not in RATE_COLS else f"{v:.2f}"

    with open(CSV_PATH, "w", newline="") as f:
        w = csv.DictWriter(f, COLS, lineterminator="\n")
        w.writeheader()
        for key in sorted(rows):
            w.writerow({c: rows[key].get(c, "") for c in COLS})
    print("wrote", CSV_PATH)


if __name__ == "__main__":
    main()
    update_ohlc()
