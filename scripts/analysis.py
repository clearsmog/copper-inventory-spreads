"""Fit the storage curve for LME copper and aluminium, test it out of sample, and write
output/results.json and docs/img/*.svg. Run scripts/fetch_data.py first."""

from __future__ import annotations

import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm

from copper_inventory_spreads import data as D
from copper_inventory_spreads import model as M

ROOT = pathlib.Path(__file__).resolve().parents[1]
PERIODS = [("2008", "2014"), ("2015", "2020"), ("2021", "2026")]
# ICSG press release, 23 Nov 2026: world refined copper usage 2025, kt (preliminary)
ICSG_USAGE_2025_KT = 28_159


def fit_dict(f: M.Fit) -> dict:
    return {"coefs": f.coefs, "t": f.tvalues, "r2": f.r2, "n": f.n, "first": f.first, "last": f.last}


def rolling_slope(m: pd.DataFrame, window: int = 60) -> pd.DataFrame:
    rows = []
    for i in range(window, len(m) + 1):
        w = m.iloc[i - window:i]
        res = sm.OLS(w["y"], sm.add_constant(w["log_stock"])).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
        rows.append((w.index[-1], res.params["log_stock"], res.bse["log_stock"], res.rsquared))
    return pd.DataFrame(rows, columns=["date", "slope", "se", "r2"]).set_index("date")


def complete_months(m: pd.DataFrame, daily: pd.DataFrame) -> pd.DataFrame:
    """Drop the current month while it is still running (fewer than 15 trading days)."""
    last = m.index[-1]
    days = daily.loc[last: last + pd.offsets.MonthEnd(0)]
    return m.iloc[:-1] if len(days) < 15 else m


def metal_block(metal: str, rate: pd.Series) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    daily = D.lme(metal)
    m = complete_months(M.monthly(daily, rate), daily)
    out = {"sample": {"first": m.index[0].strftime("%Y-%m"), "last": m.index[-1].strftime("%Y-%m"), "months": len(m)}}
    out["fits"] = {"log": fit_dict(M.fit(m, ["log_stock"])), "inverse": fit_dict(M.fit(m, ["inv_stock"]))}
    out["oos"] = {"log": M.expanding_out_of_sample(m, ["log_stock"]),
                  "inverse": M.expanding_out_of_sample(m, ["inv_stock"])}
    out["periods"] = {f"{a}-{b}": fit_dict(M.fit(m.loc[a:b], ["log_stock"])) for a, b in PERIODS}
    ch = m[["y", "log_stock"]].diff().dropna()
    out["changes"] = {"fit": fit_dict(M.fit(ch, ["log_stock"])),
                      "oos": M.expanding_out_of_sample(ch, ["log_stock"])}
    last = daily.iloc[-1]
    r = float(rate.iloc[-1])
    out["latest"] = {"date": daily.index[-1].strftime("%Y-%m-%d"), "cash": float(last["cash"]), "m3": float(last["m3"]),
                     "spread_usd": float(last["cash"] - last["m3"]), "stock": float(last["stock"]), "rate": r,
                     "y": float(M.carry_adjusted(daily["cash"], daily["m3"], rate).iloc[-1])}
    return out, m, daily


def global_block(m_cu: pd.DataFrame, rate: pd.Series) -> tuple[dict, pd.DataFrame]:
    """LME + SHFE copper stocks (SHFE weekly, monthly mean), from 2015."""
    shfe = D.shfe_stocks()[("total", "cu")].resample("MS").mean().rename("shfe")
    g = m_cu.join(shfe, how="inner").dropna(subset=["shfe"])
    g["stock"] = g["stock"] + g["shfe"]
    g["log_stock"] = np.log(g["stock"])
    lme_only = m_cu.loc[g.index]
    out = {"sample": {"first": g.index[0].strftime("%Y-%m"), "last": g.index[-1].strftime("%Y-%m"), "months": len(g)},
           "lme_plus_shfe": {"fit": fit_dict(M.fit(g, ["log_stock"])),
                             "oos": M.expanding_out_of_sample(g, ["log_stock"], min_months=36)},
           "lme_only_same_months": {"fit": fit_dict(M.fit(lme_only, ["log_stock"])),
                                    "oos": M.expanding_out_of_sample(lme_only, ["log_stock"], min_months=36)}}
    return out, g


def shock(res_cu: dict, f: M.Fit, label: str, stock_now: float) -> dict:
    """Stock at which the fitted spread is flat (cash = 3M) and at USD 100/t
    backwardation, at today's rate and 3M price, and the draw from today's stock."""
    lt = res_cu["latest"]
    r, m3 = lt["rate"], lt["m3"]
    flat, back100 = M.stock_at(f, r), M.stock_at(f, 100 / m3 * M.QUARTER + r)
    return {"model": label, "stock_now": stock_now,
            "fitted_spread_now_usd": M.y_to_spread_usd(M.y_at(f, stock_now), r, m3),
            "actual_spread_now_usd": lt["spread_usd"],
            "stock_at_flat": flat, "draw_to_flat": stock_now - flat,
            "stock_at_back100": back100, "draw_to_back100": stock_now - back100,
            "spread_change_per_100kt_draw_usd": M.y_to_spread_usd(M.y_at(f, stock_now - 1e5), 0, m3)
            - M.y_to_spread_usd(M.y_at(f, stock_now), 0, m3)}


def main():
    rate = D.usd_rate_3m()
    res = {}
    res["cu"], m_cu, daily_cu = metal_block("cu", rate)
    res["al"], m_al, _ = metal_block("al", rate)
    res["cu"]["global"], g = global_block(m_cu, rate)
    lt = res["cu"]["latest"]
    res["cu"]["latest"]["days_of_world_use"] = lt["stock"] / (ICSG_USAGE_2025_KT * 1000 / 365)
    shfe_now = float(D.shfe_stocks()[("total", "cu")].iloc[-1])
    res["cu"]["latest"]["shfe_stock"] = shfe_now
    res["cu"]["shock"] = [
        shock(res["cu"], M.fit(g, ["log_stock"]), "LME + SHFE, 2015-2026", lt["stock"] + shfe_now),
        shock(res["cu"], M.fit(m_cu, ["log_stock"]), "LME only, 2008-2026", lt["stock"]),
    ]
    roll = {k: rolling_slope(v) for k, v in (("cu", m_cu), ("al", m_al))}
    res["rolling_slope"] = {k: {"last": v.index[-1].strftime("%Y-%m"), "slope_last": float(v["slope"].iloc[-1]),
                                "r2_last": float(v["r2"].iloc[-1]),
                                "share_significant": float((v["slope"] + 2 * v["se"] < 0).mean())}
                            for k, v in roll.items()}
    (ROOT / "output").mkdir(exist_ok=True)
    (ROOT / "output" / "results.json").write_text(json.dumps(res, indent=2))
    fg_ = M.fit(g, ["log_stock"])
    g["fitted_usd"] = [M.y_to_spread_usd(M.y_at(fg_, st), r_, m3) for st, r_, m3 in zip(g["stock"], g["rate"], g["m3"])]
    resid = g["spread_usd"] - g["fitted_usd"]
    res["cu"]["global"]["residual_usd"] = {
        "sd": float(resid.std()), "last_month": g.index[-1].strftime("%Y-%m"), "last": float(resid.iloc[-1]),
        "mean_2025_2026": float(resid.loc["2025":].mean()), "mean_2015_2024": float(resid.loc[:"2024"].mean())}
    (ROOT / "output" / "results.json").write_text(json.dumps(res, indent=2))
    chart(m_cu, g, roll, res)
    chart_fitted(g)
    for k in ("cu", "al"):
        r = res[k]
        print(k, r["sample"], "R2 log", round(r["fits"]["log"]["r2"], 3), "OOS", round(r["oos"]["log"]["oos_r2"], 3),
              "| inv", round(r["fits"]["inverse"]["r2"], 3), round(r["oos"]["inverse"]["oos_r2"], 3))
        for p, f in r["periods"].items():
            print("  ", p, round(f["coefs"]["log_stock"], 4), "t", round(f["t"]["log_stock"], 1), "R2", round(f["r2"], 3))
    print(json.dumps(res["cu"]["global"], indent=1)[:1500])
    print(json.dumps(res["cu"]["shock"], indent=1), json.dumps(res["cu"]["latest"], indent=1), res["rolling_slope"])


def chart(m_cu, g, roll, res):
    img = ROOT / "docs" / "img"
    img.mkdir(parents=True, exist_ok=True)
    colors = ["#2563eb", "#d97706", "#059669"]
    for theme in ["light", "dark"]:
        fg, bg, grid = ("#1f2937", "#ffffff", "#e5e7eb") if theme == "light" else ("#e5e7eb", "#0d1117", "#30363d")
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.0), facecolor=bg)
        for ax in axes:
            ax.set_facecolor(bg); ax.tick_params(colors=fg, labelsize=8); ax.set_axisbelow(True); ax.grid(color=grid, lw=0.6)
            for s in ax.spines.values():
                s.set_color(grid)
        a = axes[0]
        for (p0, p1), c in zip(PERIODS, colors):
            w = m_cu.loc[p0:p1]
            a.scatter(w["stock"] / 1e3, w["y"] * 100, s=12, color=c, alpha=0.8, label=f"{p0}-{p1}")
            f = res["cu"]["periods"][f"{p0}-{p1}"]["coefs"]
            x = np.linspace(w["stock"].min(), w["stock"].max(), 50)
            a.plot(x / 1e3, (f["const"] + f["log_stock"] * np.log(x)) * 100, color=c, lw=1.4)
        lt = res["cu"]["latest"]
        a.scatter([lt["stock"] / 1e3], [lt["y"] * 100], s=60, marker="*", color=fg, zorder=5, label=f"{lt['date']}")
        a.axhline(0, color=grid, lw=1)
        a.set_xlabel("LME copper stock, kt (monthly mean)", color=fg, fontsize=9)
        a.set_title("LME copper: carry-adjusted cash-3M spread, % a year", color=fg, fontsize=10, loc="left")
        a.legend(fontsize=8, frameon=False, labelcolor=fg)
        b = axes[1]
        for (k, v), c, name in zip(roll.items(), colors, ["Copper", "Aluminium"]):
            b.plot(v.index, v["slope"] * 100, color=c, lw=1.5, label=name)
            b.fill_between(v.index, (v["slope"] - 2 * v["se"]) * 100, (v["slope"] + 2 * v["se"]) * 100, color=c, alpha=0.15, lw=0)
        b.axhline(0, color=fg, lw=0.8)
        b.set_title("Spread response to log stock, rolling 60 months (±2 HAC s.e.)", color=fg, fontsize=10, loc="left")
        b.set_ylabel("pp a year per 1.0 change in log stock", color=fg, fontsize=8)
        b.legend(fontsize=8, frameon=False, labelcolor=fg)
        fig.tight_layout()
        with plt.rc_context({"svg.hashsalt": "copper-inventory-spreads"}):
            fig.savefig(img / f"storage-{theme}.svg", facecolor=bg, metadata={"Date": None})
        plt.close(fig)


def chart_fitted(g):
    img = ROOT / "docs" / "img"
    for theme in ["light", "dark"]:
        fg, bg, grid = ("#1f2937", "#ffffff", "#e5e7eb") if theme == "light" else ("#e5e7eb", "#0d1117", "#30363d")
        fig, ax = plt.subplots(figsize=(11, 3.4), facecolor=bg)
        ax.set_facecolor(bg); ax.tick_params(colors=fg, labelsize=8); ax.set_axisbelow(True); ax.grid(color=grid, lw=0.6)
        for s in ax.spines.values():
            s.set_color(grid)
        ax.plot(g.index, g["spread_usd"], color="#2563eb", lw=1.4, label="LME cash-3M, monthly mean")
        ax.plot(g.index, g["fitted_usd"], color="#d97706", lw=1.4, label="Fitted from LME + SHFE stock (2015-2026 curve)")
        ax.axhline(0, color=fg, lw=0.6)
        ax.set_title("LME copper cash-3M spread, USD/t: actual and implied by visible stocks", color=fg, fontsize=10, loc="left")
        ax.legend(fontsize=8, frameon=False, labelcolor=fg, loc="upper left")
        fig.tight_layout()
        with plt.rc_context({"svg.hashsalt": "copper-inventory-spreads"}):
            fig.savefig(img / f"fitted-{theme}.svg", facecolor=bg, metadata={"Date": None})
        plt.close(fig)


if __name__ == "__main__":
    main()
