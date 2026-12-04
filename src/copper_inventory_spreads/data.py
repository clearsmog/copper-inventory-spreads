"""Load the raw files from data/raw/ into tidy pandas objects."""

from __future__ import annotations

import json
import pathlib
import re

import pandas as pd

from .fetch import RAW

MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"], start=1)}


def _num(s: str) -> float:
    s = s.replace(",", "").strip()
    return float(s) if s and s != "-" else float("nan")


def parse_westmetall(html: str) -> pd.DataFrame:
    """Rows of (date, cash, 3-month, stock) from one Westmetall year table."""
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(cells) < 4:
            continue
        m = re.match(r"(\d{1,2})\. (\w+) (\d{4})", cells[0])
        if not m or m.group(2) not in MONTHS:
            continue
        date = pd.Timestamp(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
        rows.append((date, _num(cells[1]), _num(cells[2]), _num(cells[3])))
    return pd.DataFrame(rows, columns=["date", "cash", "m3", "stock"])


def lme(metal: str) -> pd.DataFrame:
    """Daily LME cash settlement, 3-month price (USD/t) and LME stock (t), 2008 onward."""
    frames = [parse_westmetall(p.read_text(encoding="utf-8", errors="replace"))
              for p in sorted((RAW / "westmetall").glob(f"{metal}_*.html"))]
    df = pd.concat(frames).drop_duplicates("date").set_index("date").sort_index()
    return df.dropna(subset=["cash", "m3"])


def fred(series: str, percent: bool = True) -> pd.Series:
    """A FRED series; percent rates come back as decimals."""
    df = pd.read_csv(RAW / "fred" / f"{series}.csv", parse_dates=["observation_date"], na_values=".")
    s = df.set_index("observation_date")[series].dropna().astype(float)
    return s / 100 if percent else s


def cny_per_usd() -> pd.Series:
    return fred("DEXCHUS", percent=False)


def usd_rate_3m() -> pd.Series:
    """Annual USD funding rate, decimal, daily. SOFR from April 2018; before that the OECD
    3-month interbank rate (monthly, carried forward). The monthly series is used where
    SOFR has no value yet."""
    sofr = fred("SOFR")
    ib = fred("IR3TIB01USM156N").resample("D").ffill()
    return pd.concat([ib[ib.index < sofr.index.min()], sofr]).sort_index()


SHFE_LABELS = {"铜": "cu", "铝": "al"}


def _shfe_json(path: pathlib.Path) -> dict[str, tuple[float, float]]:
    d = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for r in d["o_cursor"]:
        label = r["VARNAME"].split("$$")[0].strip()
        if r["WHABBRNAME"].startswith("总计") and label in SHFE_LABELS:
            out[SHFE_LABELS[label]] = (float(r["SPOTWGHTS"]), float(r["WRTWGHTS"]))
    return out



def _shfe_html(path: pathlib.Path) -> dict[str, tuple[float, float]]:
    t = path.read_text(encoding="utf-8")
    out = {}
    for block in re.split(r"<table[^>]*>", t)[1:]:
        text = " ".join(re.sub(r"<[^>]+>", " ", block.split("</table>")[0]).split())
        lab = re.search(r"(\S+) 单位：吨", text)  # product name sits just before the unit note
        label = lab.group(1) if lab else ""
        if label not in SHFE_LABELS:
            continue
        m = re.search(r"(?<!商品)总计 (-?[\d,]+) (-?[\d,]+) (-?[\d,]+) (-?[\d,]+)", text)
        if m:
            out[SHFE_LABELS[label]] = (_num(m.group(3)), _num(m.group(4)))
    return out


def shfe_stocks() -> pd.DataFrame:
    """Weekly SHFE warehouse stocks (t): total and on warrant, copper and aluminium."""
    rows = []
    for p in sorted((RAW / "shfe").glob("2*.*")):
        date = pd.Timestamp(p.stem)
        got = _shfe_json(p) if p.suffix == ".json" else _shfe_html(p)
        for metal, (total, warrant) in got.items():
            if metal in ("cu", "al"):
                rows.append((date, metal, total, warrant))
    df = pd.DataFrame(rows, columns=["date", "metal", "total", "warrant"])
    return df.pivot(index="date", columns="metal", values=["total", "warrant"])


def shfe_cu0() -> pd.DataFrame:
    df = pd.read_csv(RAW / "shfe" / "cu0_daily.csv", parse_dates=["date"])
    return df.set_index("date")


def cftc_copper() -> pd.DataFrame:
    """Weekly COMEX copper managed-money positions (lots of 25,000 lb)."""
    d = json.loads((RAW / "cftc" / "copper_disaggregated.json").read_text())
    df = pd.DataFrame(d)
    df["date"] = pd.to_datetime(df["report_date_as_yyyy_mm_dd"])
    cols = {"open_interest_all": "oi", "m_money_positions_long_all": "mm_long",
            "m_money_positions_short_all": "mm_short"}
    df = df.set_index("date")[list(cols)].rename(columns=cols).astype(float)
    df["mm_net"] = df["mm_long"] - df["mm_short"]
    return df.sort_index()




def parse_lme_totals(path: pathlib.Path) -> pd.DataFrame:
    """One LME stock breakdown file ("Metals Totals Report" sheet): closing stock, open
    and cancelled tonnage by location, one row per metal and location.

    The file comes from lme.com behind a free login. The LME's website terms allow
    personal use only and bar automated download and redistribution, so the files are
    downloaded by hand and nothing derived from them is committed (output/private/)."""
    raw = pd.read_excel(path, sheet_name="Metals Totals Report", header=None, engine="calamine")
    rows, metal = [], None
    for _, r in raw.iterrows():
        c0, c1 = r[0], r[1]
        if pd.isna(c0) and isinstance(c1, str):
            metal = c1.strip()
        elif isinstance(c0, str) and isinstance(c1, str) and c0 != "Country/Region" and metal:
            rows.append((metal, c0.strip(), c1.strip(), float(r[5]), float(r[6]), float(r[7])))
    df = pd.DataFrame(rows, columns=["metal", "country", "location", "stock", "open", "cancelled"])
    df["date"] = pd.Timestamp(re.search(r"(\d{8})", path.name).group(1))
    return df


def lme_breakdown() -> pd.DataFrame:
    return pd.concat([parse_lme_totals(p) for p in sorted((RAW / "lme").glob("*.xls"))], ignore_index=True)
