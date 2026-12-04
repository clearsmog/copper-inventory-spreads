"""Theory of storage on LME data: the cash-3M spread against visible stocks.

The spread is put on a carry basis. Holding metal for three months costs interest plus
rent; with nothing to gain from holding it, the 3-month price sits above cash by that
cost (full-carry contango). So

    carry_adjusted = (cash - 3M) / 3M * 4 + r

is the annualised spread with the interest leg added back: the convenience yield of
holding metal, net of storage cost. It is near minus the rent (about -1% to -3% a year) in
a loose market and rises without bound as stocks run out. Kaldor (1939) and Working
(1948) set out the relation; Fama and French (1987) find it in metals futures. It is
convex in stocks. References with DOIs are in the README.

Fits are on calendar-month averages. Levels, not changes, are regressed, because the
storage relation is a level relation: the spread is the price of holding stock today.
Both sides are persistent, so standard errors are Newey-West (HAC), and the out-of-sample
test also reports a last-month benchmark, which a persistent series beats easily if the
model adds nothing.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm

QUARTER = 4.0  # 3-month spread to annual rate


def carry_adjusted(cash: pd.Series, m3: pd.Series, rate: pd.Series) -> pd.Series:
    """Annualised cash-3M spread plus the USD rate, decimal per year."""
    r = rate.reindex(cash.index, method="ffill")
    return (cash - m3) / m3 * QUARTER + r


def monthly(lme: pd.DataFrame, rate: pd.Series) -> pd.DataFrame:
    df = lme.copy()
    df["rate"] = rate.reindex(df.index, method="ffill")
    df["spread_usd"] = df["cash"] - df["m3"]
    df["y"] = carry_adjusted(df["cash"], df["m3"], rate)
    m = df.resample("MS").mean().dropna(subset=["y", "stock"])
    m["log_stock"] = np.log(m["stock"])
    m["inv_stock"] = 1e5 / m["stock"]  # per 100 kt, so coefficients read easily
    return m


@dataclass(frozen=True)
class Fit:
    form: str
    coefs: dict[str, float]
    tvalues: dict[str, float]
    r2: float
    n: int
    first: str
    last: str


def fit(m: pd.DataFrame, x: list[str], y: str = "y", form: str = "") -> Fit:
    d = m[[y, *x]].dropna()
    res = sm.OLS(d[y], sm.add_constant(d[x])).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
    return Fit(form or "+".join(x), {k: float(v) for k, v in res.params.items()},
               {k: float(v) for k, v in res.tvalues.items()}, float(res.rsquared), len(d),
               d.index.min().strftime("%Y-%m"), d.index.max().strftime("%Y-%m"))


def predict(f: Fit, row: pd.Series | dict) -> float:
    return f.coefs["const"] + sum(v * row[k] for k, v in f.coefs.items() if k != "const")


def expanding_out_of_sample(m: pd.DataFrame, x: list[str], y: str = "y", min_months: int = 60) -> dict:
    """Fit on every earlier month, then predict this month's spread from this month's
    stock. As in the wheat model, this tests the response to inventory, not a forecast
    of inventory. Two benchmarks: the historical mean (what the R2 is measured against)
    and last month's spread (persistence)."""
    d = m[[y, *x]].dropna()
    e_model, e_mean, e_last = [], [], []
    for i in range(min_months, len(d)):
        train, test = d.iloc[:i], d.iloc[i]
        res = sm.OLS(train[y], sm.add_constant(train[x])).fit()
        pred = res.params["const"] + sum(res.params[k] * test[k] for k in x)
        e_model.append(test[y] - pred)
        e_mean.append(test[y] - train[y].mean())
        e_last.append(test[y] - train[y].iloc[-1])
    em, en, el = (np.array(v) for v in (e_model, e_mean, e_last))
    return {"oos_r2": float(1 - (em ** 2).sum() / (en ** 2).sum()),
            "rmse_model": float(np.sqrt((em ** 2).mean())),
            "rmse_mean": float(np.sqrt((en ** 2).mean())),
            "rmse_last": float(np.sqrt((el ** 2).mean())),
            "n": len(em), "first": d.index[min_months].strftime("%Y-%m")}


def stock_at(f: Fit, y_target: float) -> float:
    """Stock (t) at which the fitted curve gives `y_target`. Log or inverse form."""
    a = f.coefs["const"]
    if "log_stock" in f.coefs:
        return float(np.exp((y_target - a) / f.coefs["log_stock"]))
    if "inv_stock" in f.coefs:
        return float(1e5 * f.coefs["inv_stock"] / (y_target - a))
    raise ValueError(f.form)


def y_at(f: Fit, stock: float) -> float:
    return predict(f, {"log_stock": np.log(stock), "inv_stock": 1e5 / stock})


def y_to_spread_usd(y: float, rate: float, m3: float) -> float:
    """Back from the carry-adjusted rate to a cash-3M spread in USD/t."""
    return (y - rate) / QUARTER * m3
