import json

import numpy as np
import pandas as pd
import pytest

from copper_inventory_spreads import data as D
from copper_inventory_spreads import model as M


def test_full_carry_contango_gives_zero_carry_adjusted_spread():
    # 3M sits above cash by exactly three months' interest: no convenience yield, no rent
    r = 0.04
    idx = pd.date_range("2020-01-01", periods=3)
    cash = pd.Series(10_000.0, idx)
    m3 = cash * (1 + r / M.QUARTER)
    y = M.carry_adjusted(cash, m3, pd.Series(r, idx))
    assert y.abs().max() < 1e-3


def test_backwardation_raises_the_carry_adjusted_spread():
    idx = pd.date_range("2020-01-01", periods=1)
    y = M.carry_adjusted(pd.Series(10_100.0, idx), pd.Series(10_000.0, idx), pd.Series(0.0, idx))
    assert y.iloc[0] == pytest.approx(0.04)


def test_spread_usd_round_trip():
    y = M.carry_adjusted(pd.Series([10_050.0]), pd.Series([10_000.0]), pd.Series([0.03]))
    assert M.y_to_spread_usd(y.iloc[0], 0.03, 10_000.0) == pytest.approx(50.0)


@pytest.mark.parametrize("form", ["log_stock", "inv_stock"])
def test_stock_at_inverts_the_fitted_curve(form):
    f = M.Fit(form, {"const": 0.3, form: -0.02 if form == "log_stock" else 0.04}, {}, 0.5, 100, "", "")
    for stock in (80_000.0, 250_000.0):
        assert M.stock_at(f, M.y_at(f, stock)) == pytest.approx(stock)


def test_out_of_sample_r2_is_one_on_an_exact_relation_and_near_zero_on_noise():
    rng = np.random.default_rng(0)
    idx = pd.date_range("2000-01-01", periods=200, freq="MS")
    x = rng.normal(size=200)
    exact = pd.DataFrame({"x": x, "y": 0.1 - 0.5 * x}, idx)
    assert M.expanding_out_of_sample(exact, ["x"])["oos_r2"] == pytest.approx(1.0)
    noise = pd.DataFrame({"x": x, "y": rng.normal(size=200)}, idx)
    assert M.expanding_out_of_sample(noise, ["x"])["oos_r2"] < 0.05


def test_parse_westmetall_reads_date_cash_3m_stock():
    html = """<table><tr><th>date</th></tr>
    <tr><td>02. January 2008</td><td>6,666.00</td><td>6,706.00</td><td>198,925</td></tr>
    <tr><td>03. December 2026</td><td>12,276.50</td><td>12,322.00</td><td>347,525</td></tr></table>"""
    df = D.parse_westmetall(html)
    assert list(df["date"]) == [pd.Timestamp("2008-01-02"), pd.Timestamp("2026-12-03")]
    assert df.iloc[1][["cash", "m3", "stock"]].tolist() == [12276.5, 12322.0, 347525.0]


def test_shfe_json_takes_the_grand_total_row(tmp_path):
    rows = [
        {"VARNAME": "铜$$COPPER", "WHABBRNAME": "合计$$Subtotal", "SPOTWGHTS": 1, "WRTWGHTS": 1},
        {"VARNAME": "铜$$COPPER", "WHABBRNAME": "保税商品总计$$Total (Bonded)", "SPOTWGHTS": 2, "WRTWGHTS": 2},
        {"VARNAME": "铜$$COPPER", "WHABBRNAME": "总计$$Total", "SPOTWGHTS": 112666, "WRTWGHTS": 32104},
        {"VARNAME": "铝$$ALUMINIUM", "WHABBRNAME": "总计$$Total", "SPOTWGHTS": 202328, "WRTWGHTS": 46434},
    ]
    p = tmp_path / "20150109.json"
    p.write_text(json.dumps({"o_cursor": rows}, ensure_ascii=False), encoding="utf-8")
    assert D._shfe_json(p) == {"cu": (112666.0, 32104.0), "al": (202328.0, 46434.0)}


def test_shfe_html_takes_this_weeks_total_not_bonded(tmp_path):
    cells = lambda *v: "".join(f"<td>{x}</td>" for x in v)
    html = ("<table><tr><td>本周 增减</td><td>铜</td><td>单位：吨</td></tr>"
            f"<tr>{cells('保税商品总计', 0, 0, 3000, 0)}</tr>"
            f"<tr>{cells('总计', '30,846', '6,053', '35,477', '2,044', 4631)}</tr></table>"
            "<table><tr><td>增减</td><td>铜(BC)</td><td>单位：吨</td></tr>"
            f"<tr>{cells('总计', 1, 1, 9, 9)}</tr></table>")
    p = tmp_path / "20261127.html"
    p.write_text(html, encoding="utf-8")
    assert D._shfe_html(p) == {"cu": (35477.0, 2044.0)}


def test_parse_lme_totals_reads_blocks_by_metal(tmp_path):
    # synthetic file in the layout of the LME "Metals Totals Report" sheet; no LME data
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Metals Totals Report"
    header = ["Country/Region", "Location", "Opening Stock", "Delivered In", "Delivered Out",
              "Closing Stock", "Open Tonnage", "Cancelled Tonnage"]
    for metal, rows in (("Cobalt", [("Belgium", "Antwerp", 5, 5, 0)]),
                        ("Copper", [("USA", "New Orleans", 100, 90, 10), ("Taiwan", "Kaohsiung", 20, 5, 15)])):
        ws.append([None, metal]); ws.append([]); ws.append(header)
        for c, loc, st, op, ca in rows:
            ws.append([c, loc, st, 0, 0, st, op, ca])
        ws.append(["Total", None, 0, 0, 0, 0, 0, 0])
    p = tmp_path / "Metals Reports_20261202.xls"
    wb.save(p)
    df = D.parse_lme_totals(p)
    cu = df[df.metal == "Copper"]
    assert cu["location"].tolist() == ["New Orleans", "Kaohsiung"]
    assert cu[["stock", "open", "cancelled"]].sum().tolist() == [120.0, 95.0, 25.0]
    assert (df["date"] == pd.Timestamp("2026-12-02")).all()
