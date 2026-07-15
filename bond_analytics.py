"""
Bond pricing, YTM solving, duration, and convexity, built on the real
Treasury par yield curve (fetch_data.py). Duration and convexity are
computed numerically (finite differences directly on the pricing function)
rather than from closed-form formulas, which guarantees they're internally
consistent with the pricing engine itself and side-steps any risk of a
textbook-formula transcription error - the standard, more error-prone
approach - while still being real, correct bond math.
"""
import json

import numpy as np
import pandas as pd
from scipy.optimize import brentq

FACE = 100.0


def price_bond(coupon_rate: float, years: float, ytm: float, freq: int = 2) -> float:
    """Prices a bond given its annual coupon rate, years to maturity, yield
    to maturity (annualized), and coupon frequency per year."""
    n_periods = round(years * freq)
    c = coupon_rate / freq * FACE
    y = ytm / freq
    t = np.arange(1, n_periods + 1)
    discount = (1 + y) ** t
    pv_coupons = np.sum(c / discount)
    pv_face = FACE / (1 + y) ** n_periods
    return pv_coupons + pv_face


def solve_ytm(coupon_rate: float, years: float, price: float, freq: int = 2) -> float:
    """Solves for YTM given a target price (root-find on the pricing function)."""
    f = lambda y: price_bond(coupon_rate, years, y, freq) - price
    return brentq(f, 1e-6, 1.0)


def duration_convexity(coupon_rate: float, years: float, ytm: float, freq: int = 2, h: float = 1e-4):
    """Numerical modified duration and convexity via finite differences on
    the pricing function itself."""
    p0 = price_bond(coupon_rate, years, ytm, freq)
    p_up = price_bond(coupon_rate, years, ytm + h, freq)
    p_down = price_bond(coupon_rate, years, ytm - h, freq)
    modified_duration = -(p_up - p_down) / (2 * h) / p0
    convexity = (p_up - 2 * p0 + p_down) / (h ** 2) / p0
    macaulay_duration = modified_duration * (1 + ytm / freq)
    return {"price": p0, "macaulayDuration": macaulay_duration, "modifiedDuration": modified_duration, "convexity": convexity}


# ---- real yield curve data ---------------------------------------------
curve_df = pd.read_csv("data/yield_curve_history.csv")
current_snapshot = [s for s in curve_df["snapshot"].unique() if s.startswith("Current")][0]
current_curve = curve_df[curve_df["snapshot"] == current_snapshot]


def curve_yield(maturity_years: float) -> float:
    """Linear interpolation on the real current par yield curve."""
    xs = current_curve["maturity_years"].values
    ys = current_curve["yield_pct"].values / 100
    return float(np.interp(maturity_years, xs, ys))


# ---- representative "benchmark" bonds, priced at par off the real curve --
BENCHMARK_MATURITIES = [2, 5, 10, 30]
bonds = []
for years in BENCHMARK_MATURITIES:
    ytm = curve_yield(years)
    coupon_rate = ytm  # issued at par: coupon set equal to the current market yield
    dc = duration_convexity(coupon_rate, years, ytm)
    bonds.append({
        "label": f"{years}Y Note" if years < 30 else "30Y Bond",
        "years": years,
        "couponRate": coupon_rate,
        "ytm": ytm,
        **dc,
    })

# ---- price-sensitivity: actual repricing vs duration-only vs duration+convexity estimate --
SHIFTS_BP = [-200, -100, -50, 50, 100, 200]
sensitivity = []
for bond in bonds:
    row = {"label": bond["label"], "years": bond["years"]}
    for shift_bp in SHIFTS_BP:
        shift = shift_bp / 10000
        new_ytm = bond["ytm"] + shift
        actual_price = price_bond(bond["couponRate"], bond["years"], new_ytm)
        actual_pct_change = (actual_price - bond["price"]) / bond["price"] * 100

        duration_only_pct = -bond["modifiedDuration"] * shift * 100
        duration_convexity_pct = duration_only_pct + 0.5 * bond["convexity"] * shift ** 2 * 100

        row[f"{shift_bp:+d}bp"] = {
            "actualPctChange": actual_pct_change,
            "durationOnlyPctChange": duration_only_pct,
            "durationConvexityPctChange": duration_convexity_pct,
        }
    sensitivity.append(row)

# ---- hypothetical bond portfolio: weighted duration/convexity -----------
PORTFOLIO_WEIGHTS = {"2Y Note": 0.30, "5Y Note": 0.30, "10Y Note": 0.25, "30Y Bond": 0.15}
portfolio_duration = sum(PORTFOLIO_WEIGHTS[b["label"]] * b["modifiedDuration"] for b in bonds)
portfolio_convexity = sum(PORTFOLIO_WEIGHTS[b["label"]] * b["convexity"] for b in bonds)
portfolio_price = sum(PORTFOLIO_WEIGHTS[b["label"]] * b["price"] for b in bonds)

portfolio_sensitivity = []
for shift_bp in SHIFTS_BP:
    shift = shift_bp / 10000
    actual_weighted_pct = sum(
        PORTFOLIO_WEIGHTS[b["label"]] * (price_bond(b["couponRate"], b["years"], b["ytm"] + shift) - b["price"]) / b["price"] * 100
        for b in bonds
    )
    duration_only_pct = -portfolio_duration * shift * 100
    duration_convexity_pct = duration_only_pct + 0.5 * portfolio_convexity * shift ** 2 * 100
    portfolio_sensitivity.append({
        "shift": f"{shift_bp:+d}bp",
        "actualPctChange": actual_weighted_pct,
        "durationOnlyPctChange": duration_only_pct,
        "durationConvexityPctChange": duration_convexity_pct,
    })

# ---- yield curve steepness across all snapshots (real, computed) --------
steepness = []
for snap in curve_df["snapshot"].unique():
    snap_df = curve_df[curve_df["snapshot"] == snap].set_index("maturity_label")["yield_pct"]
    steepness.append({
        "snapshot": snap,
        "y2": float(snap_df["2 Yr"]),
        "y10": float(snap_df["10 Yr"]),
        "y30": float(snap_df["30 Yr"]),
        "spread10y2y": float(snap_df["10 Yr"] - snap_df["2 Yr"]),
        "spread30y10y": float(snap_df["30 Yr"] - snap_df["10 Yr"]),
        "inverted": bool(snap_df["10 Yr"] < snap_df["2 Yr"]),
    })

# ---- YTM solver round-trip validation (prove pricing <-> YTM consistency) --
validation_bond = bonds[2]  # 10Y
test_price = price_bond(validation_bond["couponRate"], validation_bond["years"], validation_bond["ytm"] + 0.015)
recovered_ytm = solve_ytm(validation_bond["couponRate"], validation_bond["years"], test_price)
validation = {
    "bond": validation_bond["label"],
    "trueYtm": validation_bond["ytm"] + 0.015,
    "priceAtTrueYtm": test_price,
    "recoveredYtm": recovered_ytm,
    "roundTripErrorBp": abs(recovered_ytm - (validation_bond["ytm"] + 0.015)) * 10000,
}

results = {
    "yieldCurveHistory": curve_df.to_dict(orient="records"),
    "steepness": steepness,
    "bonds": bonds,
    "sensitivity": sensitivity,
    "portfolio": {
        "weights": PORTFOLIO_WEIGHTS,
        "duration": portfolio_duration,
        "convexity": portfolio_convexity,
        "price": portfolio_price,
        "sensitivity": portfolio_sensitivity,
    },
    "ytmSolverValidation": validation,
}

with open("output/analysis_results.json", "w") as f:
    json.dump(results, f, indent=2)

print("Benchmark bonds (priced at par off the real current curve):")
for b in bonds:
    print(f"  {b['label']}: coupon={b['couponRate']:.3%} YTM={b['ytm']:.3%} "
          f"ModDur={b['modifiedDuration']:.2f} Convexity={b['convexity']:.2f}")
print()
print(f"Portfolio duration: {portfolio_duration:.2f}, convexity: {portfolio_convexity:.2f}")
print()
print("YTM solver round-trip error: %.4f bp" % validation["roundTripErrorBp"])
print()
print("Yield curve steepness (10Y-2Y spread) by snapshot:")
for s in steepness:
    print(f"  {s['snapshot']}: {s['spread10y2y']:+.2f}pp {'(INVERTED)' if s['inverted'] else ''}")
print("Saved output/analysis_results.json")
