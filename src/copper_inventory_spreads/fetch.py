"""Download the public inputs into data/raw/ (gitignored), one cached file per request.

A file already on disk is not fetched again, except the current year's Westmetall table
and anything passed with refresh=True. Requests are spaced out: these are small public
sites, not APIs.
"""

from __future__ import annotations

import datetime as dt
import pathlib
import time

import requests

ROOT = pathlib.Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
UA = {"User-Agent": "Mozilla/5.0 (research script; personal use)"}

WESTMETALL = "https://www.westmetall.com/en/markdaten.php?action=table&field={field}&year={year}"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
CFTC = ("https://publicreporting.cftc.gov/resource/72hh-3qpy.json"
        "?$where=cftc_contract_market_code='085692'&$limit=5000&$order=report_date_as_yyyy_mm_dd")
SHFE_JSON = "https://www.shfe.com.cn/data/tradedata/future/weeklydata/{d}weeklystock.dat"
SHFE_HTML = "https://www.shfe.com.cn/data/tradedata/future/stockdata/weeklystock_{d}/ZH/all.html"

METAL_FIELDS = {"cu": "LME_Cu_cash", "al": "LME_Al_cash"}


def _get(url: str, path: pathlib.Path, refresh: bool = False, pause: float = 1.0,
         headers: dict | None = None) -> pathlib.Path | None:
    if path.exists() and not refresh:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    r = requests.get(url, headers=UA if headers is None else headers, timeout=60)
    time.sleep(pause)
    if r.status_code != 200:
        return None
    path.write_bytes(r.content)
    return path


def westmetall(metal: str, first_year: int = 2008, last_year: int | None = None) -> list[pathlib.Path]:
    """LME cash, 3-month and stock tables, one HTML page per year."""
    last_year = last_year or dt.date.today().year
    out = []
    for y in range(first_year, last_year + 1):
        p = _get(WESTMETALL.format(field=METAL_FIELDS[metal], year=y),
                 RAW / "westmetall" / f"{metal}_{y}.html", refresh=(y == dt.date.today().year))
        if p:
            out.append(p)
    return out


def fred(series: str) -> pathlib.Path | None:
    return _get(FRED.format(series=series), RAW / "fred" / f"{series}.csv", refresh=True, pause=0.2,
                headers={"User-Agent": "curl/8"})  # FRED stalls on browser user agents


def cftc_copper() -> pathlib.Path | None:
    return _get(CFTC, RAW / "cftc" / "copper_disaggregated.json", refresh=True, pause=0.2)


def shfe_week(day: dt.date) -> pathlib.Path | None:
    """SHFE weekly warehouse report for the week ending on `day` (or the nearest earlier
    trading day that week). Legacy JSON until Aug 2025, HTML afterwards."""
    for back in range(0, 5):
        d = day - dt.timedelta(days=back)
        s = d.strftime("%Y%m%d")
        for url, name in ((SHFE_JSON.format(d=s), f"{s}.json"), (SHFE_HTML.format(d=s), f"{s}.html")):
            path = RAW / "shfe" / name
            if path.exists():
                return path
            miss = RAW / "shfe" / "missing" / name
            if miss.exists():
                continue
            p = _get(url, path, pause=0.3)
            if p and p.stat().st_size > 2000 and b"<title>404</title>" not in p.read_bytes()[:3000]:
                return p
            if p:
                p.unlink()
            miss.parent.mkdir(parents=True, exist_ok=True)
            miss.touch()
    return None


def shfe_weeks(first: dt.date = dt.date(2015, 1, 9), last: dt.date | None = None) -> list[pathlib.Path]:
    from concurrent.futures import ThreadPoolExecutor

    last = last or dt.date.today()
    days = [first + dt.timedelta(days=7 * i) for i in range((last - first).days // 7 + 1)]
    with ThreadPoolExecutor(max_workers=4) as pool:  # SHFE answers slowly; four at a time
        return [p for p in pool.map(shfe_week, days) if p]


def shfe_cu0() -> pathlib.Path:
    """SHFE copper continuous (main) contract, daily, via AkShare's Sina client."""
    import akshare as ak

    path = RAW / "shfe" / "cu0_daily.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    ak.futures_zh_daily_sina(symbol="CU0").to_csv(path, index=False)
    return path
