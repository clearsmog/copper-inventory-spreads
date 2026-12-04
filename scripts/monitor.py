"""Weekly copper stocks-and-spreads monitor: one self-contained HTML page at
output/monitor.html. Run scripts/fetch_data.py and scripts/analysis.py first."""

from __future__ import annotations

import io
import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from copper_inventory_spreads import data as D

ROOT = pathlib.Path(__file__).resolve().parents[1]
VAT = 1.13  # China import VAT on cathode, assumed: not checked against an official schedule
FG, GRID, C1, C2, C3 = "#1f2937", "#e5e7eb", "#2563eb", "#d97706", "#059669"


def _ax(ax, title):
    ax.set_title(title, color=FG, fontsize=10, loc="left")
    ax.grid(color=GRID, lw=0.6); ax.set_axisbelow(True); ax.tick_params(labelsize=8)
    for s in ax.spines.values():
        s.set_color(GRID)


def _svg(fig) -> str:
    buf = io.StringIO()
    with plt.rc_context({"svg.hashsalt": "copper-monitor"}):
        fig.savefig(buf, format="svg", metadata={"Date": None})
    plt.close(fig)
    s = buf.getvalue()
    return s[s.find("<svg"):]


def build(weeks: int = 104) -> str:
    res = json.loads((ROOT / "output" / "results.json").read_text())
    lme = D.lme("cu")
    shfe = D.shfe_stocks()[("total", "cu")].rename("shfe")
    cu0 = D.shfe_cu0()["close"]
    fx = D.cny_per_usd()
    cot = D.cftc_copper()
    rate = D.usd_rate_3m()
    end = lme.index[-1]
    start = end - pd.Timedelta(weeks=weeks)
    l = lme.loc[start:].copy()
    l["spread"] = l["cash"] - l["m3"]

    ratio = (cu0 / (lme["m3"] * fx.reindex(lme.index, method="ffill"))).dropna().loc[start:]
    stocks = pd.concat([lme["stock"].resample("W-FRI").last(), shfe.resample("W-FRI").last()], axis=1).loc[start:].dropna()

    charts = []
    fig, ax = plt.subplots(figsize=(6.2, 2.9)); _ax(ax, "LME copper: stock (kt, bars) and cash-3M (USD/t, line)")
    ax.bar(l.index, l["stock"] / 1e3, width=1.0, color="#cbd5e1"); ax.set_ylabel("kt", fontsize=8)
    ax2 = ax.twinx(); ax2.plot(l.index, l["spread"], color=C1, lw=1.2); ax2.axhline(0, color=FG, lw=0.6)
    ax2.tick_params(labelsize=8); ax2.set_ylabel("USD/t", fontsize=8); fig.tight_layout(); charts.append(_svg(fig))

    fig, ax = plt.subplots(figsize=(6.2, 2.9)); _ax(ax, "Visible exchange stocks, kt (week end)")
    ax.stackplot(stocks.index, stocks["stock"] / 1e3, stocks["shfe"] / 1e3, colors=[C1, C2], labels=["LME", "SHFE"], alpha=0.85)
    ax.legend(fontsize=8, frameon=False, loc="upper left"); fig.tight_layout(); charts.append(_svg(fig))

    fig, ax = plt.subplots(figsize=(6.2, 2.9)); _ax(ax, "SHFE / (LME 3M × CNY): import window")
    ax.plot(ratio.index, ratio, color=C3, lw=1.0)
    ax.axhline(VAT, color=FG, lw=0.8, ls="--", label="1.13: VAT only (assumed)")
    ax.legend(fontsize=7, frameon=False, loc="lower left")
    fig.tight_layout(); charts.append(_svg(fig))

    c = cot.loc[start:]
    fig, ax = plt.subplots(figsize=(6.2, 2.9)); _ax(ax, "COMEX copper: managed money net, lots (CFTC)")
    ax.bar(c.index, c["mm_net"], width=5, color=[C1 if v >= 0 else C2 for v in c["mm_net"]])
    fig.tight_layout(); charts.append(_svg(fig))

    def at(series, ago):
        s = series.dropna()
        return s.loc[: s.index[-1] - pd.Timedelta(weeks=ago)].iloc[-1]

    spread = lme["cash"] - lme["m3"]
    rows = [
        ("LME cash, USD/t", lme["cash"], "{:,.0f}"),
        ("LME cash-3M, USD/t (+ = backwardation)", spread, "{:+,.1f}"),
        ("LME stock, kt", lme["stock"] / 1e3, "{:,.1f}"),
        ("SHFE stock, kt (weekly)", shfe / 1e3, "{:,.1f}"),
        ("SHFE / (LME 3M × CNY)", ratio, "{:.3f}"),
        ("COMEX managed money net, lots", cot["mm_net"], "{:+,.0f}"),
    ]
    table = "".join(
        f"<tr><td>{name}</td>" + "".join(f"<td>{fmt.format(at(s, w))}</td>" for w in (0, 1, 4, 52)) + "</tr>"
        for name, s, fmt in rows)

    lt = res["cu"]["latest"]
    sh = res["cu"]["shock"][0]
    oos = res["cu"]["global"]["lme_plus_shfe"]["oos"]
    note = (f"LME + SHFE copper stock: {sh['stock_now'] / 1e3:,.1f} kt (LME {lt['stock'] / 1e3:,.1f}, SHFE {lt['shfe_stock'] / 1e3:,.1f}); "
            f"LME alone is about {lt['days_of_world_use']:.1f} days of 2025 world refined use. "
            f"The 2015–2026 storage curve puts the cash-3M spread at {sh['fitted_spread_now_usd']:+,.0f} USD/t at that stock; "
            f"it is {lt['spread_usd']:+,.1f}, so the spread is tighter than visible stocks imply. "
            f"Model fit: out-of-sample R² {oos['oos_r2']:.2f} against the historical mean since {oos['first']}, "
            f"but last month's spread still predicts better (RMSE {oos['rmse_last']:.2%} against {oos['rmse_model']:.2%} a year).")
    rate_now = float(rate.iloc[-1])

    css = ("body{font:14px/1.45 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#1f2937;max-width:1320px;margin:24px auto;padding:0 16px}"
           "table{border-collapse:collapse;margin:8px 0 16px}td,th{padding:4px 10px;border-bottom:1px solid #e5e7eb;text-align:right}"
           "td:first-child,th:first-child{text-align:left}.grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}"
           ".grid svg{width:100%;height:auto}.note{background:#f9fafb;border-left:3px solid #2563eb;padding:8px 12px}"
           "small{color:#6b7280}")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Copper stocks and spreads monitor, {end:%d %b %Y}</title>
<style>{css}</style></head><body>
<h1>Copper stocks and spreads monitor</h1>
<p><small>Data to {end:%d %b %Y} (LME), SHFE week ending {shfe.index[-1]:%d %b %Y}, CFTC report {cot.index[-1]:%d %b %Y}.
USD rate {rate_now:.2%}. Personal build on public data; not investment advice.</small></p>
<p class="note">{note}</p>
<table><tr><th></th><th>Latest</th><th>1 week ago</th><th>4 weeks ago</th><th>52 weeks ago</th></tr>{table}</table>
<div class="grid">{''.join(f'<div>{c}</div>' for c in charts)}</div>
<p><small>Sources: LME prices and stocks via Westmetall; SHFE weekly warehouse report; SHFE CU0 via Sina (AkShare);
CNY per USD, SOFR: FRED; CFTC disaggregated futures-only report. The SHFE price includes VAT; the 1.13 line is VAT only,
without duty, freight or financing, and the VAT rate is assumed. SHFE closes before the LME official price is set.</small></p>
</body></html>"""


if __name__ == "__main__":
    out = ROOT / "output" / "monitor.html"
    out.write_text(build())
    print(out)
