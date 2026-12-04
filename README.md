# Copper inventory and spreads

How tight is copper? This repository measures it the way a metals desk reads it: the
LME cash-3M spread against visible exchange stocks. It fits the storage curve for LME
copper and aluminium over 2008–2026, tests it out of sample, sizes how far stocks would
have to fall to flip the copper market into backwardation, and ends with a weekly
stocks-and-spreads monitor.

The method is the one in my wheat model ([food-commodity-risk](https://github.com/clearsmog/food-commodity-risk)):
stocks-to-use against price, in and out of sample against a historical-mean benchmark.
Here the price is the spread, which is the market's price for holding inventory.

Personal build on public data only. Built with AI coding agents (Claude Code). Not
investment advice.

**Contents:** [Results](#results-at-a-glance) · [Data](#data) · [Method](#method) · [Findings](#findings) · [Desk note](#desk-note-4-december-2026) · [Limits](#limits) · [Run](#run) · [References](#references)

## Results at a glance

| Question | Answer |
|---|---|
| Do LME copper stocks explain the LME cash-3M spread, 2008–2026? | In sample, partly: R² **0.29** (227 months). Out of sample, no: R² **−0.08** against the historical mean from 2013 |
| Why does it fail out of sample? | The relation has faded. The slope on log stock was **−0.052** in 2008–2014 (R² **0.61**), **−0.016** in 2015–2020 (R² **0.16**) and **−0.009** in 2021–2026, not significant (t **−1.0**, R² **0.03**). LME stock alone has stopped measuring copper tightness |
| Does adding SHFE stocks help? | Yes. Over 2015–2026 LME + SHFE stocks give R² **0.20** and out-of-sample R² **0.19** from 2018, against **0.15** and **0.13** for LME stocks alone over the same months |
| Does it beat last month's spread? | No. The spread is persistent: last month's value predicts it with an RMSE of **1.73%** a year against **2.23%** for the model. The model prices inventory; it is not a spread forecast |
| Aluminium? | The curve holds better: R² **0.44** in sample, **0.47** out of sample from 2013. But the slope comes from 2021–2026 (**−0.044**, t **−2.7**); in 2008–2020 it is not significant |
| Where is copper today (3 Dec 2026)? | LME **347.5 kt**, SHFE **30.0 kt**. Cash-3M **−45.5** USD/t. The 2015–2026 curve puts it at **−91** USD/t at that stock: the spread is about **$45/t tighter** than visible stocks imply |
| Is that new? | Yes. Actual minus fitted spread averaged **−$9/t** over 2015–2024 and **+$75/t** over 2025–2026, with **+$146/t** in Nov 2026 (residual s.d. **$51/t**). The gap opened in 2025, when US tariff risk pulled metal to COMEX, whose stocks the curve does not count (see the desk note) |
| What does a stock draw do? | On the LME + SHFE curve, a 100 kt draw from today widens the spread by about **$23/t**. The curve puts a flat spread at **111 kt** of LME + SHFE stock, a draw of **267 kt** |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/storage-dark.svg">
  <img alt="Left: LME copper carry-adjusted cash-3M spread against LME stock, monthly, 2008-2026, with a separate fitted curve for 2008-2014, 2015-2020 and 2021-2026; the curve flattens in each later period and the 3 Dec 2026 point sits above the later curves. Right: the rolling 60-month slope of the spread on log stock for copper drifts from about -7 to near zero, while aluminium's is unstable" src="docs/img/storage-light.svg">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/fitted-dark.svg">
  <img alt="LME copper cash-3M spread in USD per tonne, monthly mean, 2015-2026, against the spread implied by LME plus SHFE stock; the two track closely until 2024, then the actual spread runs well above the implied one through 2025 and 2026" src="docs/img/fitted-light.svg">
</picture>

## Data

All inputs are fetched by `scripts/fetch_data.py` into `data/raw/`, which is not
committed (see [DATA-LICENSE.md](DATA-LICENSE.md)).

| Series | Source | Coverage |
|---|---|---|
| LME copper and aluminium: cash settlement, 3-month, LME stock (daily) | LME data republished by Westmetall | Jan 2008 – Dec 2026 |
| SHFE copper and aluminium warehouse stocks, total and on warrant (weekly) | Shanghai Futures Exchange weekly report: JSON to Aug 2025, HTML from Oct 2025 | Jan 2015 – Dec 2026, 610 weeks |
| USD funding rate | SOFR from Apr 2018; OECD 3-month interbank rate before (FRED) | 2008 – 2026 |
| SHFE copper continuous contract CU0, CNY per USD | Sina via AkShare; FRED `DEXCHUS` | monitor only |
| COMEX copper managed-money positions | CFTC disaggregated Commitments of Traders | monitor only |
| World refined copper usage 2025: 28,159 kt | ICSG press release, 23 Nov 2026 | converts stock to days of use |

Not used, and why: COMEX warehouse stocks have no free history (CME publishes today's
file only and its terms forbid scripted access). The LME's cancelled-warrant breakdown
needs an LME account for the current year and is paid before it. Yangshan premiums and
spot TC/RCs are behind price-reporting-agency paywalls.

## Method

- **Spread on a carry basis.** `y = (cash − 3M) / 3M × 4 + r`, the annualised spread
  with the interest leg added back. Holding metal costs interest plus rent, so in a loose
  market the 3-month price sits above cash by about that cost and `y` is near minus the
  rent. As stocks run down, holding metal earns a convenience yield and `y` rises. This is
  the theory of storage (Kaldor 1939; Working 1948); Fama and French (1987) test it on
  metals futures.
- **Monthly averages** of daily data, calendar months, current month dropped until it
  has 15 trading days.
- **Curve.** OLS of `y` on log stock (and on 1/stock as a check), Newey-West standard
  errors with 12 lags, because both series are persistent. Levels, not changes: the
  storage relation is a level relation. A regression in monthly changes is reported as a
  check.
- **Out of sample.** Expanding window: fit on every earlier month, predict this month's
  `y` from this month's stock. The R² is against the historical mean. Last month's `y` is
  reported as a second, harder benchmark. As in the wheat model, this tests the price
  response to inventory, not a forecast of inventory.
- **Sizing.** The fitted curve is inverted to the stock at which the spread is flat
  (cash = 3M) and at $100/t backwardation, at today's rate and 3M price.

## Findings

### Copper: the LME stock signal has faded

Full sample, LME stocks only:

| Form | Slope | t | R² | OOS R² (from 2013-01) |
|---|---|---|---|---|
| log stock | −0.027 | −4.6 | 0.29 | −0.08 |
| 1 / stock (per 100 kt) | 0.043 | 4.0 | 0.24 | −0.29 |
| monthly changes | −0.027 | −3.4 | 0.10 | 0.01 |

By period (log stock):

| Period | Slope | t | R² | Months |
|---|---|---|---|---|
| 2008–2014 | −0.052 | −3.7 | 0.61 | 84 |
| 2015–2020 | −0.016 | −2.2 | 0.16 | 72 |
| 2021–2026 | −0.009 | −1.0 | 0.03 | 71 |

The out-of-sample test starts in 2013, so its first fits learn the steep 2008–2012 curve
and then meet a market where the same stock level means less. The curve did not move by
a level shift alone: the slope itself fell by four fifths.

### Copper: SHFE stocks restore part of it

Same months (2015-01 to 2026-11, 143), OOS from 2018-01 (107 months):

| Stock measure | Slope | t | R² | OOS R² | RMSE model | RMSE hist. mean | RMSE last month |
|---|---|---|---|---|---|---|---|
| LME + SHFE | −0.024 | −5.6 | 0.20 | 0.19 | 2.23% | 2.48% | 1.73% |
| LME only | −0.018 | −3.2 | 0.15 | 0.13 | 2.30% | 2.48% | 1.73% |

Copper moves between exchanges. Counting both of the two with free stock data makes the
curve steeper and the fit better. The third exchange, COMEX, is the one the data cannot
cover, and it is where the 2025–2026 gap opens.

### Aluminium

| Form | Slope | t | R² | OOS R² (from 2013-04) |
|---|---|---|---|---|
| log stock | −0.033 | −5.9 | 0.44 | 0.47 |
| 1 / stock (per 100 kt) | 0.352 | 6.9 | 0.45 | 0.46 |

By period the slope is −0.009 (t −1.0) in 2008–2014, −0.013 (t −1.1) in 2015–2020 and
−0.044 (t −2.7, R² 0.25) in 2021–2026. The full-sample fit comes mostly from the move
between periods: LME aluminium stock fell from millions of tonnes to about 212 kt, and the
spread moved from deep contango into backwardation with it (+$103/t on 3 Dec 2026). It is
a strong result across regimes and a weak one within them.

## Desk note, 4 December 2026

**Copper: visible stocks say loose; the spread says tighter.**

- LME stock is 347.5 kt and rising (162.8 kt a year ago), about 4.5 days of 2025 world
  refined use. SHFE stock is 30.0 kt (88.9 kt a year ago). Together they are 377.5 kt.
- LME cash-3M is −$45.5/t: contango, but less than the −$91/t the 2015–2026 storage
  curve gives for 377.5 kt. Since the start of 2025 the spread has run on average $75/t
  above the curve. Before 2025 the gap averaged −$9/t.
- The likely reason is stock the curve cannot see. CME held 44% of global exchange
  copper stock in May 2026, and 222 kt of LME copper sat in US ports, as US tariff risk
  pulled metal to COMEX ([Home, May 2026](https://www.mining.com/web/column-copper-braces-for-another-round-of-us-tariff-roulette/)).
  LME stock counted at 347.5 kt may be less available than the number implies: at the end
  of November 2025, 95% of LME registered copper was Chinese and Russian brands, after the
  desirable brands for US delivery had been exhausted ([Home, Jan 2026](https://www.mining.com/web/column-us-tariff-pull-on-copper-drains-chinas-bonded-warehouses)).
  Both readings are hypotheses; the cancelled-warrant breakdown by location and brand
  would test them, and it is not in the free data.
- Sizing: on the curve, each 100 kt of LME + SHFE draw adds about $23/t to the spread.
  The curve is shallow; a squeeze comes from who holds the warrants, which stock totals
  do not show.
- Positioning: COMEX managed money is net long 23,581 lots (24 Nov), down from 57,547 a
  year ago. The SHFE / (LME 3M × CNY) ratio is 1.153, above the 1.13 VAT-only line.

The weekly monitor (`output/monitor.html`) carries these figures with charts.

## Limits

- **The model prices inventory; it does not forecast spreads.** Last month's spread beats
  it out of sample. Its use is the residual: how far the spread sits from what visible
  stocks imply.
- **Visible stocks are not all stocks.** COMEX, bonded Chinese stock and off-warrant LME
  metal are missing. 2025–2026 shows what that costs.
- **One-day squeezes** (a dominant warrant holder) sit in the monthly means as outliers.
  Monthly averaging softens them; it does not remove them.
- **Westmetall is a copy of LME data**, not the LME's official feed. Its prices are the
  LME official settlement and 3-month prices, not the closing prices on lme.com. Its stock
  column is dated one business day after the LME's stock date; monthly means barely move.
- **Import ratio.** SHFE closes before the LME official price is set, and the 13% VAT is
  assumed, not taken from an official schedule. Duty, freight and financing are left out.

## Run

```sh
uv sync
uv run python scripts/fetch_data.py   # about 10 minutes the first time (SHFE weekly files)
uv run python scripts/analysis.py     # output/results.json, docs/img/*.svg
uv run python scripts/monitor.py      # output/monitor.html
uv run pytest
```

## Licence

Code, text and charts: MIT ([LICENSE](LICENSE)). Data: not committed; each publisher's
terms apply ([DATA-LICENSE.md](DATA-LICENSE.md)).

## References

- Fama, E. F. and French, K. R. (1987). Commodity futures prices: some evidence on
  forecast power, premiums, and the theory of storage. *Journal of Business* 60(1), 55. https://doi.org/10.1086/296385
- Kaldor, N. (1939). Speculation and economic stability. *Review of Economic Studies*
  7(1), 1. https://doi.org/10.2307/2967593
- Working, H. (1948). Theory of the inverse carrying charge in futures markets. *Journal
  of Farm Economics* 30(1), 1. https://doi.org/10.2307/1232678
- Home, A. (2026, 28 May). Column: Copper braces for another round of US tariff roulette.
  Reuters column, via mining.com.
  https://www.mining.com/web/column-copper-braces-for-another-round-of-us-tariff-roulette/
- Home, A. (2026, 7 January). Column: US tariff pull on copper drains China's bonded warehouses.
  Reuters column, via mining.com.
  https://www.mining.com/web/column-us-tariff-pull-on-copper-drains-chinas-bonded-warehouses
- International Copper Study Group (2026, 23 November). Monthly press release.
  https://icsg.org/download/2026-11-23-monthly-press-release/?wpdmdl=9434
