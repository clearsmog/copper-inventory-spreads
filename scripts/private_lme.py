"""Personal-use check of the 2025-2026 spread gap against the LME stock breakdown.

Reads month-end LME stock breakdown files downloaded by hand from lme.com into
data/raw/lme/ and writes output/private/ (gitignored). The LME's website terms (clause 3)
allow personal use only and bar automated download and redistribution of the data or
anything derived from it: do not commit or share the output.
"""

from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

from copper_inventory_spreads import data as D
from copper_inventory_spreads import model as M

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "private"


def main():
    b = D.lme_breakdown()
    cu = b[b.metal == "Copper"].copy()
    cu["us"] = cu["country"].eq("USA")
    by = cu.groupby(["date", "us"])[["stock", "open", "cancelled"]].sum().unstack("us")
    t = pd.DataFrame({
        "lme_stock": by["stock"].sum(axis=1), "us_stock": by[("stock", True)],
        "cancelled": by["cancelled"].sum(axis=1), "us_cancelled": by[("cancelled", True)]})
    t["non_us_stock"] = t["lme_stock"] - t["us_stock"]
    t["us_share"] = t["us_stock"] / t["lme_stock"]
    t["cancelled_ratio"] = t["cancelled"] / t["lme_stock"]
    t["non_us_cancelled_ratio"] = (t["cancelled"] - t["us_cancelled"]) / t["non_us_stock"]

    # the public 2015-2026 storage curve on LME + SHFE stock, as in scripts/analysis.py
    rate = D.usd_rate_3m()
    lme = D.lme("cu")
    m = M.monthly(lme, rate)
    shfe_w = D.shfe_stocks()[("total", "cu")]
    g = m.join(shfe_w.resample("MS").mean().rename("shfe"), how="inner").dropna(subset=["shfe"])
    g["stock"] = g["stock"] + g["shfe"]
    g["log_stock"] = np.log(g["stock"])
    if len(lme.loc[g.index[-1]:]) < 15:  # current month still running, as in analysis.py
        g = g.iloc[:-1]
    f = M.fit(g, ["log_stock"])

    rows = []
    for d, r in t.iterrows():
        # prices of day d; Westmetall dates the same stock one business day later, so the
        # LME file's own stock is used here
        px = lme.loc[:d].iloc[-1]
        shfe = float(shfe_w.loc[:d].iloc[-1])
        rr = float(rate.loc[:d].iloc[-1])
        spot = float(px["cash"] - px["m3"])
        fit_all = M.y_to_spread_usd(M.y_at(f, r["lme_stock"] + shfe), rr, px["m3"])
        fit_non_us = M.y_to_spread_usd(M.y_at(f, r["non_us_stock"] + shfe), rr, px["m3"])
        rows.append((d, spot, fit_all, fit_non_us, shfe))
    s = pd.DataFrame(rows, columns=["date", "spread", "fit_all_stock", "fit_non_us_stock", "shfe"]).set_index("date")
    t = t.join(s)
    t["resid_all"] = t["spread"] - t["fit_all_stock"]

    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / "lme_breakdown_monthly.csv")
    corr = t[["resid_all", "us_share", "cancelled_ratio", "non_us_cancelled_ratio"]].corr()["resid_all"]
    fmt = t.assign(**{c: t[c] / 1e3 for c in ["lme_stock", "us_stock", "non_us_stock", "shfe"]})
    cols = ["lme_stock", "us_stock", "non_us_stock", "us_share", "cancelled_ratio", "non_us_cancelled_ratio",
            "spread", "fit_all_stock", "fit_non_us_stock", "resid_all"]
    md = ["# LME copper stock breakdown, month ends 2026 (personal use, do not share)", "",
          "Stocks in kt. Spreads in USD/t (+ = backwardation). Fitted spreads use the public 2015-2026",
          "LME + SHFE storage curve, once with all LME stock and once with LME stock outside the US.", "",
          fmt[cols].round(3).to_markdown(), "",
          "Correlation of the residual (actual - fitted on all stock) with:", "",
          corr.drop("resid_all").round(2).to_markdown(), "",
          f"Months: {len(t)}. Descriptive only: 12 points, no inference."]
    (OUT / "lme_breakdown.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
