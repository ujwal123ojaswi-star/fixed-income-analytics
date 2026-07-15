# Fixed Income Analytics — Bond Pricing, Duration, Convexity & Yield Curve

Bond pricing, yield-to-maturity solving, duration/convexity risk measures, and yield curve analysis built on real, live, public US Treasury par yield curve data (no API key needed) — including the real 2022-2023 yield curve inversion and its subsequent normalization through 2026.

## What it does

**Yield Curve Analysis** (`fetch_data.py`)
- Pulls real daily Treasury par yield curve rates (1 month through 30 years) directly from Treasury.gov for year-end 2022-2025 plus the current date.
- Computes 10Y-2Y and 30Y-10Y spreads across all five snapshots — the curve is genuinely inverted at year-end 2022 (-0.53pp) and 2023 (-0.35pp), then un-inverts through 2024-2026, matching the real, publicly known rate-hiking-cycle story.

**Bond Pricing & Risk** (`bond_analytics.py`)
- Prices bonds from first principles (discounted cash flows) and solves for YTM via root-finding, validated with a round-trip test (price → solve YTM → recover the original yield to within 0.0001bp).
- Computes Modified Duration and Convexity **numerically** — via finite differences directly on the pricing function — rather than from closed-form textbook formulas, so the risk measures are guaranteed internally consistent with the pricer itself.
- Builds 4 benchmark bonds (2Y, 5Y, 10Y, 30Y) priced at par off the real current curve, then stress-tests each with ±50/100/200bp parallel yield shifts, comparing actual repricing against a duration-only estimate and a duration+convexity estimate — demonstrating exactly how much convexity improves the approximation for large rate moves.
- Aggregates a hypothetical multi-bond portfolio's weighted duration and convexity and stress-tests it the same way.

**Deliverable** (`build_workbook.py` → `output/Fixed_Income_Analytics_Workbook.xlsx`)
- Yield Curve History (with an evolution chart), Benchmark Bonds, Sensitivity Analysis, and Portfolio Duration tabs.

## Stack

Python (`requests`, `pandas`/`numpy`, `scipy.optimize` for YTM root-finding), openpyxl (Excel workbook with native charts).

## Repo layout

```
fetch_data.py        pulls real Treasury yield curve snapshots
bond_analytics.py     pricing, YTM solver, duration/convexity, sensitivity, portfolio
build_workbook.py     Excel workbook build
data/, output/        pulled yield curve data + analysis results
```
