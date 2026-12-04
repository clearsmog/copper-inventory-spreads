# Data licence

The MIT licence in `LICENSE` covers the code and the text and charts written for this
repository. No third-party data file is committed: `scripts/fetch_data.py` downloads each
input from its publisher into `data/raw/`, which is gitignored. The results in `output/`
are statistics computed from that data; the charts plot it.

| Input | Publisher | Source | Terms |
|---|---|---|---|
| LME copper and aluminium cash, 3-month and stock, daily | London Metal Exchange data, as republished by Westmetall GmbH & Co. KG | `https://www.westmetall.com/en/markdaten.php?action=table&field=LME_Cu_cash&year=<year>` | Westmetall's imprint reserves copyright and allows reuse only with its consent. The LME licenses its own data. Fetch for personal research only |
| SHFE weekly warehouse stocks | Shanghai Futures Exchange | `https://www.shfe.com.cn/data/tradedata/future/weeklydata/<date>weeklystock.dat` (to Aug 2025), `https://www.shfe.com.cn/data/tradedata/future/stockdata/weeklystock_<date>/ZH/all.html` (from Oct 2025) | see the source |
| SHFE copper continuous contract (CU0), daily | Sina Finance, via the AkShare client | `akshare.futures_zh_daily_sina("CU0")` | see the source |
| SOFR, OECD 3-month USD interbank rate, CNY per USD | Federal Reserve Bank of New York, OECD, Federal Reserve Board, via FRED | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=<SOFR, IR3TIB01USM156N, DEXCHUS>` | see the source |
| COMEX copper Commitments of Traders, disaggregated | US Commodity Futures Trading Commission | `https://publicreporting.cftc.gov/resource/72hh-3qpy.json` (contract 085692) | public domain |
| World refined copper usage, 2025 (one number) | International Copper Study Group | press release of 23 Nov 2026, `https://icsg.org/download/2026-11-23-monthly-press-release/?wpdmdl=9434` | see the source |
