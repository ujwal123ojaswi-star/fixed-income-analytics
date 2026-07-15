"""Pulls real, public daily Treasury par yield curve rates (no API key
needed) for year-end snapshots 2022-2025 plus the current date, to show the
real 2022-2023 inversion and its subsequent normalization through 2026."""
import io

import pandas as pd
import requests

URL = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv"

MATURITY_COLS = ["1 Mo", "2 Mo", "3 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr", "20 Yr", "30 Yr"]
MATURITY_YEARS = [1 / 12, 2 / 12, 3 / 12, 6 / 12, 1, 2, 3, 5, 7, 10, 20, 30]


def fetch_year(year: int) -> pd.DataFrame:
    resp = requests.get(URL.format(year=year), timeout=30)
    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text))
    df["Date"] = pd.to_datetime(df["Date"])
    return df.sort_values("Date")


snapshots = {}

# year-end snapshots for 2022-2025 (real, historical)
for year in (2022, 2023, 2024, 2025):
    df = fetch_year(year)
    last_row = df.iloc[-1]
    snapshots[f"FY{year} year-end ({last_row['Date'].date().isoformat()})"] = {
        m: float(last_row[m]) for m in MATURITY_COLS
    }

# current snapshot (most recent trading day in 2026)
df_2026 = fetch_year(2026)
last_row_2026 = df_2026.iloc[-1]
snapshots[f"Current ({last_row_2026['Date'].date().isoformat()})"] = {
    m: float(last_row_2026[m]) for m in MATURITY_COLS
}

out_rows = []
for label, rates in snapshots.items():
    for maturity_label, maturity_years in zip(MATURITY_COLS, MATURITY_YEARS):
        out_rows.append({
            "snapshot": label,
            "maturity_label": maturity_label,
            "maturity_years": maturity_years,
            "yield_pct": rates[maturity_label],
        })

out_df = pd.DataFrame(out_rows)
out_df.to_csv("data/yield_curve_history.csv", index=False)

print("Snapshots pulled:", list(snapshots.keys()))
print(out_df.head(15).to_string(index=False))
print("Saved data/yield_curve_history.csv")
