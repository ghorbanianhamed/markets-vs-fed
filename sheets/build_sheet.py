import datetime as dt, calendar
from openpyxl import Workbook
from openpyxl.chart import LineChart, AreaChart, Reference
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation

wb = Workbook()
dash = wb.active; dash.title = "Dashboard"
mon = wb.create_sheet("Monthly")
yr = wb.create_sheet("Yearly")
spx = wb.create_sheet("Raw_SPX")
btc = wb.create_sheet("Raw_BTC")
gold = wb.create_sheet("Raw_Gold")
fed = wb.create_sheet("Raw_Fed")
notes = wb.create_sheet("Notes")

H = Font(bold=True, color="FFFFFF"); HF = PatternFill("solid", fgColor="1F3864")
def header(ws, cols):
    for i, c in enumerate(cols, 1):
        cell = ws.cell(1, i, c); cell.font = H; cell.fill = HF
        cell.alignment = Alignment(horizontal="center")

# ---- raw live-data sheets ----
spx["A1"] = '=GOOGLEFINANCE("INDEXSP:.INX","close",DATE(2000,1,1),TODAY(),"DAILY")'
btc["A1"] = '=GOOGLEFINANCE("CURRENCY:BTCUSD","price",DATE(2009,1,1),TODAY(),"DAILY")'
gold["A1"] = '=IMPORTDATA("https://raw.githubusercontent.com/datasets/gold-prices/main/data/monthly.csv")'
fed["A1"] = '=IMPORTDATA("https://fred.stlouisfed.org/graph/fredgraph.csv?id=FEDFUNDS&cosd=1999-01-01")'
for ws in (gold, fed):
    ws["D1"] = '=ARRAYFORMULA(IF(A1:A3000="","",IF(ISNUMBER(A1:A3000),TEXT(A1:A3000,"yyyy-mm"),LEFT(A1:A3000,7))))'
    ws["E1"] = '=ARRAYFORMULA(IFERROR(VALUE(B1:B3000),""))'
    ws["C1"] = "key →"

# ---- Monthly ----
header(mon, ["Month end", "S&P 500", "Gold (USD/oz)", "Bitcoin (USD)", "Fed funds rate (%)",
             "S&P 500 m/m %", "Gold m/m %", "Bitcoin m/m %"])
N = 372; LAST = N + 1
A = f"A2:A{LAST}"
fut = f'DATE(YEAR({A}),MONTH({A}),1)>TODAY()'
mon["A2"] = f'=ARRAYFORMULA(TO_DATE(EOMONTH(DATE(2000,SEQUENCE({N}),1),0)))'
mon["B2"] = f'=ARRAYFORMULA(IF({fut},"",IFERROR(VLOOKUP({A}+0.9999,Raw_SPX!$A$2:$B$9000,2,TRUE),"")))'
mon["C2"] = f'=ARRAYFORMULA(IF({fut},"",IFERROR(VLOOKUP(TEXT({A},"yyyy-mm"),Raw_Gold!$D$1:$E$3000,2,FALSE),"")))'
mon["D2"] = f'=ARRAYFORMULA(IF({fut},"",IFERROR(VLOOKUP({A}+0.9999,Raw_BTC!$A$2:$B$9000,2,TRUE),"")))'
mon["E2"] = f'=ARRAYFORMULA(IF({fut},"",IFERROR(VLOOKUP(TEXT({A},"yyyy-mm"),Raw_Fed!$D$1:$E$3000,2,FALSE),"")))'
for j, col in enumerate("BCD"):
    mon.cell(3, 6 + j, f'=ARRAYFORMULA(IF(({col}3:{col}{LAST}="")+({col}2:{col}{LAST-1}=""),"",TO_PERCENT({col}3:{col}{LAST}/{col}2:{col}{LAST-1}-1)))')
mon.freeze_panes = "B2"

# ---- Yearly ----
header(yr, ["Year", "S&P 500 (year end)", "Gold (Dec avg)", "Bitcoin (year end)", "Fed funds avg (%)",
            "S&P 500 y/y %", "Gold y/y %", "Bitcoin y/y %"])
years = list(range(2000, 2031)); YLAST = len(years) + 1
rng = lambda c: f"Monthly!${c}$2:${c}${LAST}"
YA = f"A2:A{YLAST}"
yr["A2"] = f"=SEQUENCE({len(years)},1,2000)"
for c, idx, lag in (("B", 2, 0), ("C", 3, -1), ("D", 4, 0)):
    yr[f"{c}2"] = (f'=ARRAYFORMULA(IF(DATE({YA},1,1)>TODAY(),"",IFERROR(VLOOKUP(IF({YA}=YEAR(TODAY()),'
                   f'EOMONTH(TODAY(),{lag}),DATE({YA},12,31)),Monthly!$A$2:$D${LAST},{idx},TRUE),"")))')
for i, y in enumerate(years):
    r = i + 2
    yr[f"E{r}"] = (f'=IF(DATE($A{r},1,1)>TODAY(),"",IFERROR(AVERAGEIFS({rng("E")},{rng("A")},">="&DATE($A{r},1,1),'
                   f'{rng("A")},"<="&DATE($A{r},12,31)),""))')
for j, col in enumerate("BCD"):
    yr.cell(3, 6 + j, f'=ARRAYFORMULA(IF(({col}3:{col}{YLAST}="")+({col}2:{col}{YLAST-1}=""),"",TO_PERCENT({col}3:{col}{YLAST}/{col}2:{col}{YLAST-1}-1)))')
yr.freeze_panes = "B2"

# ---- Dashboard controls ----
dash["A1"] = "Markets vs. the Fed — S&P 500, Gold, Bitcoin & Fed Funds Rate since 2000"
dash["A1"].font = Font(bold=True, size=16)
ctrl = [("Frequency", "Monthly"), ("From year", 2000), ("To year", 2026), ("View", "Growth of 100")]
for i, (k, v) in enumerate(ctrl):
    dash.cell(3 + i, 1, k).font = Font(bold=True)
    c = dash.cell(3 + i, 2, v); c.fill = PatternFill("solid", fgColor="FFF2CC")
dash["C3"] = "← change these dropdowns: Monthly/Yearly, years, view"
dash["A8"] = "Growth of 100 = each asset rebased to 100 at its first value in the window (Bitcoin from its first available price)."
dash["A8"].font = Font(italic=True, color="666666")
dv1 = DataValidation(type="list", formula1='"Monthly,Yearly"'); dv1.add("B3")
yrs = ",".join(str(y) for y in range(2000, 2031))
dv2 = DataValidation(type="list", formula1=f'"{yrs}"'); dv2.add("B4"); dv2.add("B5")
dv3 = DataValidation(type="list", formula1='"Growth of 100,Price"'); dv3.add("B6")
for dv in (dv1, dv2, dv3): dash.add_data_validation(dv)

# Chart table (H:L shown in charts), filtered raw data in N:R
for col, t in zip("HIJKL", ["Period", "S&P 500", "Gold", "Bitcoin", "Fed funds rate (%)"]):
    dash[f"{col}1"] = t; dash[f"{col}1"].font = H; dash[f"{col}1"].fill = HF
for col, t in zip("NOPQR", ["date/year", "S&P 500", "Gold", "Bitcoin", "Fed rate"]):
    dash[f"{col}1"] = t; dash[f"{col}1"].font = Font(bold=True, color="888888")
dash["N2"] = (f'=IF($B$3="Monthly",'
              f'FILTER(Monthly!$A$2:$E${LAST},YEAR(Monthly!$A$2:$A${LAST})>=$B$4,YEAR(Monthly!$A$2:$A${LAST})<=$B$5,'
              f'DATE(YEAR(Monthly!$A$2:$A${LAST}),MONTH(Monthly!$A$2:$A${LAST}),1)<=TODAY()),'
              f'FILTER(Yearly!$A$2:$E${YLAST},Yearly!$A$2:$A${YLAST}>=$B$4,Yearly!$A$2:$A${YLAST}<=$B$5,'
              f'Yearly!$A$2:$A${YLAST}<=YEAR(TODAY())))')
dash["H2"] = '=ARRAYFORMULA(IF(N2:N400="","",IF($B$3="Monthly",TEXT(N2:N400,"mmm yyyy"),TEXT(N2:N400,"0"))))'
for out, src in zip("IJK", "OPQ"):
    dash[f"{out}2"] = (f'=ARRAYFORMULA(IF(({src}2:{src}400="")+($N2:$N400=""),"",IF($B$6="Price",{src}2:{src}400,'
                       f'{src}2:{src}400/INDEX(FILTER({src}2:{src}400,{src}2:{src}400<>""),1)*100)))')
dash["L2"] = '=ARRAYFORMULA(IF(N2:N400="","",R2:R400))'

ROWS = 2 + N
cats = Reference(dash, min_col=8, min_row=2, max_row=ROWS)
c1 = LineChart(); c1.title = "S&P 500, Gold, Bitcoin (left, log) vs Fed Funds Rate % (right)"
c1.y_axis.title = "Asset value (log scale)"; c1.y_axis.scaling.logBase = 10; c1.x_axis.title = "Period"
c1.add_data(Reference(dash, min_col=9, max_col=11, min_row=1, max_row=ROWS), titles_from_data=True)
c1.set_categories(cats)
colors = ["1F77B4", "D4A017", "F7931A"]
for s, col in zip(c1.series, colors):
    s.graphicalProperties.line.solidFill = col; s.graphicalProperties.line.width = 22000; s.smooth = False
c2 = LineChart()
c2.add_data(Reference(dash, min_col=12, min_row=1, max_row=ROWS), titles_from_data=True)
c2.y_axis.axId = 200; c2.y_axis.title = "Fed funds rate (%)"; c2.y_axis.crosses = "max"
c2.series[0].graphicalProperties.line.solidFill = "4E7A2B"
c2.series[0].graphicalProperties.line.width = 22000
c2.series[0].graphicalProperties.line.dashStyle = "dash"
c1 += c2
c1.legend.position = "b"
c1.height = 14; c1.width = 30
dash.add_chart(c1, "A10")
dash.column_dimensions["A"].width = 14; dash.column_dimensions["B"].width = 16
for c in "HIJKL": dash.column_dimensions[c].width = 13

notes_rows = [
    ("Sheet", "What it is"),
    ("Dashboard", "Pick Monthly/Yearly, year range and view; both charts and the table update."),
    ("Monthly", "One row per month since Jan 2000. Fills in automatically as new months arrive (to 2030)."),
    ("Yearly", "Year-end values, Fed funds yearly average, and annual % returns."),
    ("", ""),
    ("Series", "Source / definition"),
    ("S&P 500", "GOOGLEFINANCE INDEXSP:.INX — last daily close of each month (live)."),
    ("Bitcoin", "GOOGLEFINANCE CURRENCY:BTCUSD — last daily price of each month. Google's Bitcoin history starts May 2016."),
    ("Gold", "datasets/gold-prices (GitHub, World Bank / LBMA based) — monthly AVERAGE price, USD per troy ounce."),
    ("Fed funds rate", "FRED series FEDFUNDS — effective federal funds rate, monthly average (%)."),
    ("", ""),
    ("First open", "If Gold / Fed show #REF!, click the 'Allow access' banner (needed once for outside data)."),
    ("Tip", "To change the log scale or chart style: double-click a chart → Customize → Vertical axis."),
]
for i, (a, b) in enumerate(notes_rows, 1):
    notes.cell(i, 1, a); notes.cell(i, 2, b)
    if a in ("Sheet", "Series"):
        notes.cell(i, 1).font = H; notes.cell(i, 1).fill = HF; notes.cell(i, 2).font = H; notes.cell(i, 2).fill = HF
notes.column_dimensions["A"].width = 16; notes.column_dimensions["B"].width = 110
mon.column_dimensions["A"].width = 12; yr.column_dimensions["A"].width = 8
for ws in (mon, yr):
    for c in "BCDEFGH": ws.column_dimensions[c].width = 16

wb.save("markets.xlsx")
print("ok", N)
