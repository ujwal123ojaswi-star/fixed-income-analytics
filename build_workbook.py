"""Builds the Fixed Income Analytics Excel workbook: Yield Curve History,
Benchmark Bonds (pricing/duration/convexity), Sensitivity Analysis
(actual vs duration vs duration+convexity), and Portfolio Duration tabs."""
import json

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

with open("output/analysis_results.json") as f:
    r = json.load(f)

GOLD = "B8952E"
DARK = "111111"
HEADER_FILL = PatternFill("solid", fgColor=GOLD)
HEADER_FONT = Font(bold=True, color="FFFFFF")
TITLE_FONT = Font(bold=True, size=14, color=DARK)


def style_header_row(ws, row, n_cols):
    for j in range(1, n_cols + 1):
        c = ws.cell(row=row, column=j)
        c.font = HEADER_FONT
        c.fill = HEADER_FILL


def write_df(ws, df, start_row):
    for j, col in enumerate(df.columns, start=1):
        ws.cell(row=start_row, column=j, value=col)
    style_header_row(ws, start_row, len(df.columns))
    for i, row in enumerate(df.itertuples(index=False), start=start_row + 1):
        for j, val in enumerate(row, start=1):
            ws.cell(row=i, column=j, value=val)
    for j, col in enumerate(df.columns, start=1):
        ws.column_dimensions[get_column_letter(j)].width = max(14, len(str(col)) + 4)
    return start_row + len(df) + 1


wb = Workbook()

# ---- Tab 1: Yield Curve History --------------------------------------------
ws1 = wb.active
ws1.title = "Yield Curve History"
ws1["A1"] = "US Treasury Par Yield Curve — Real Historical Snapshots"
ws1["A1"].font = TITLE_FONT

curve_df = pd.DataFrame(r["yieldCurveHistory"])
pivot = curve_df.pivot(index="maturity_label", columns="snapshot", values="yield_pct")
order = ["1 Mo", "2 Mo", "3 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr", "20 Yr", "30 Yr"]
pivot = pivot.reindex(order).reset_index().rename(columns={"maturity_label": "Maturity"})
end_row = write_df(ws1, pivot, 3)

chart = LineChart()
chart.title = "Yield Curve Evolution (2022 Inversion → 2026 Normalization)"
data = Reference(ws1, min_col=2, max_col=len(pivot.columns), min_row=3, max_row=2 + len(pivot))
cats = Reference(ws1, min_col=1, min_row=4, max_row=3 + len(pivot))
chart.add_data(data, titles_from_data=True)
chart.set_categories(cats)
chart.width, chart.height = 24, 12
ws1.add_chart(chart, f"A{end_row + 1}")

start2 = end_row + 22
ws1.cell(row=start2, column=1, value="Curve Steepness (10Y - 2Y spread)").font = Font(bold=True, size=12)
steep_df = pd.DataFrame(r["steepness"])[["snapshot", "y2", "y10", "y30", "spread10y2y", "spread30y10y", "inverted"]]
steep_df = steep_df.rename(columns={
    "snapshot": "Snapshot", "y2": "2Y Yield", "y10": "10Y Yield", "y30": "30Y Yield",
    "spread10y2y": "10Y-2Y Spread", "spread30y10y": "30Y-10Y Spread", "inverted": "Inverted?",
})
write_df(ws1, steep_df, start2 + 2)

# ---- Tab 2: Benchmark Bonds --------------------------------------------------
ws2 = wb.create_sheet("Benchmark Bonds")
ws2["A1"] = "Benchmark Bonds — Priced at Par off the Real Current Yield Curve"
ws2["A1"].font = TITLE_FONT
bonds_df = pd.DataFrame(r["bonds"])[["label", "years", "couponRate", "ytm", "price", "macaulayDuration", "modifiedDuration", "convexity"]]
bonds_df = bonds_df.rename(columns={
    "label": "Bond", "years": "Maturity (Yrs)", "couponRate": "Coupon Rate", "ytm": "YTM",
    "price": "Price", "macaulayDuration": "Macaulay Duration", "modifiedDuration": "Modified Duration", "convexity": "Convexity",
})
write_df(ws2, bonds_df, 3)

v = r["ytmSolverValidation"]
ws2["A10"] = "YTM Solver Round-Trip Validation"
ws2["A10"].font = Font(bold=True, size=12)
ws2["A11"] = f"Bond: {v['bond']}, True YTM: {v['trueYtm']:.4%}, Price at True YTM: {v['priceAtTrueYtm']:.4f}"
ws2["A12"] = f"YTM Recovered by Solver: {v['recoveredYtm']:.4%} (round-trip error: {v['roundTripErrorBp']:.4f} bp)"

# ---- Tab 3: Sensitivity Analysis --------------------------------------------
ws3 = wb.create_sheet("Sensitivity Analysis")
ws3["A1"] = "Price Sensitivity — Actual Repricing vs Duration-Only vs Duration+Convexity Estimate"
ws3["A1"].font = TITLE_FONT
row_cursor = 3
for bond in r["sensitivity"]:
    ws3.cell(row=row_cursor, column=1, value=f"{bond['label']} ({bond['years']}Y)").font = Font(bold=True, size=12)
    row_cursor += 1
    headers = ["Yield Shift", "Actual % Change", "Duration-Only Est.", "Duration+Convexity Est."]
    for j, h in enumerate(headers, start=1):
        ws3.cell(row=row_cursor, column=j, value=h)
    style_header_row(ws3, row_cursor, len(headers))
    row_cursor += 1
    for shift_key in ["-200bp", "-100bp", "-50bp", "+50bp", "+100bp", "+200bp"]:
        d = bond[shift_key]
        ws3.cell(row=row_cursor, column=1, value=shift_key)
        ws3.cell(row=row_cursor, column=2, value=round(d["actualPctChange"], 4))
        ws3.cell(row=row_cursor, column=3, value=round(d["durationOnlyPctChange"], 4))
        ws3.cell(row=row_cursor, column=4, value=round(d["durationConvexityPctChange"], 4))
        row_cursor += 1
    row_cursor += 2
for col, width in zip("ABCD", [14, 18, 20, 24]):
    ws3.column_dimensions[col].width = width

# ---- Tab 4: Portfolio Duration -----------------------------------------------
ws4 = wb.create_sheet("Portfolio Duration")
ws4["A1"] = "Hypothetical Bond Portfolio — Weighted Duration & Convexity"
ws4["A1"].font = TITLE_FONT
p = r["portfolio"]
weights_rows = [{"Bond": k, "Weight": v} for k, v in p["weights"].items()]
end_row4 = write_df(ws4, pd.DataFrame(weights_rows), 3)
ws4.cell(row=end_row4 + 1, column=1, value="Portfolio Modified Duration")
ws4.cell(row=end_row4 + 1, column=2, value=round(p["duration"], 3))
ws4.cell(row=end_row4 + 2, column=1, value="Portfolio Convexity")
ws4.cell(row=end_row4 + 2, column=2, value=round(p["convexity"], 3))

start5 = end_row4 + 5
ws4.cell(row=start5, column=1, value="Portfolio Sensitivity to Parallel Yield Shifts").font = Font(bold=True, size=12)
sens_df = pd.DataFrame(p["sensitivity"]).rename(columns={
    "shift": "Yield Shift", "actualPctChange": "Actual % Change",
    "durationOnlyPctChange": "Duration-Only Est.", "durationConvexityPctChange": "Duration+Convexity Est.",
})
write_df(ws4, sens_df, start5 + 2)

wb.save("output/Fixed_Income_Analytics_Workbook.xlsx")
print("Saved output/Fixed_Income_Analytics_Workbook.xlsx")
