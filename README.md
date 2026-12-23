# Gold market ontology and trading research

A structured model of what moves the gold price, built in Python, with every link checked against real market data. On top of it sit fourteen trading strategies, each tested on IC Markets broker prices with real spreads, commissions and overnight fees.

**[Open the interactive ontology map →](https://danielbskim.github.io/gold-ontology/)**

![The ontology map: news types push economic drivers, drivers push the gold price, and tested strategies sit on the right](docs/ontology_map.png)

## What it is

The ontology (`ontology/gold_ontology.yaml`) describes the gold market in six layers:

| Layer | What it holds |
|---|---|
| Drivers | 24 economic forces on gold (real yields, the US dollar, central bank buying, ETF flows, mining costs and more), each with its mechanism and a data source |
| Relationships | 28 links between drivers and gold, each labelled with what the data showed: confirmed, weak, contradicted or not yet tested |
| News | 18 types of news (US inflation data, Fed decisions, geopolitical shocks, India's budget and more), the drivers each one pushes, and six rules about how gold reacts |
| Market clock | Trading sessions and US data release times in UK time, with measured gold reactions |
| Strategies | Fourteen trading ideas, what each one was built on, how it was tested and what happened |
| Execution | Broker costs, leverage and contract details for IC Markets |

The interactive map (`docs/index.html`) is generated from the YAML by `ontology/make_explorer.py`, so the page and the model never disagree.

## Main findings

- **The US dollar and real yields are the links that held.** Weekly correlation with gold since 2010 is −0.43 for the dollar index and −0.35 for 10-year real yields. The real-yield link roughly halved after 2022.
- **One textbook link failed.** Rising US fiscal worries were expected to lift gold, but the weekly data showed the opposite sign (−0.24).
- **Gold prices news in about five minutes.** After big US releases, gold moved $6.72 to $12.14 in the first 5 minutes, against $0.95 to $2.14 at the same time on quiet days. After that, the direction was close to a coin flip: none of 144 follow-or-fade rules held up on unseen data.

## Strategy results

Every strategy was tested out of sample, on years or months kept apart from the rest. Results are after costs, in R (multiples of the amount risked per trade) unless stated.

| Test | Strategy | Result | Status |
|---|---|---|---|
| 1 | Driver-pressure signal | −$0.23/oz a trade on the unseen half (t −0.1) | Rejected |
| 2 | Trading US data releases | −$1.69/oz a trade on the unseen half (t −0.5) | Rejected |
| 3 | ICT price action (OTE + market structure shift) | +0.34R a trade, but only 79 trades (t +1.6) | Not proven |
| 4 | ICT scalper, 1- and 3-minute charts | −0.26R a trade over 28,581 trades (t −12) | Rejected |
| – | 12-hour regression forecast | No forecasting skill (information coefficient −0.02) | Rejected |
| – | Asia-session drift | −0.31 basis points a night after costs (t −0.9) | Rejected |
| 5 | Regression-channel mean reversion | −0.04R a trade, gold hourly (t −0.6) | In a locked forward test |
| 6 | Turtle trend following, hourly | +0.16R a position across four markets (t +2.0) | In a locked forward test |
| 7 | Squeeze breakout, daily, six markets | Sharpe 0.92 from 2020 (t +2.5), 0.21 before | Not proven |
| 7 | Five other daily systems | Sharpe −0.80 to 0.54 from 2020 | Rejected |

### Test 7: a search for a high-Sharpe system

Six daily systems were run on six markets (gold, silver, Brent, Bitcoin, the US500 and the Nasdaq), with the rules and pass marks written down first in [`RULES.md`](results/test7_system_search/RULES.md). To pass, a system needed a Sharpe ratio of 1.0, a t-statistic of 2.4, a 45% hit rate and an average win 1.5 times the average loss from 2020 to 2026, after costs, plus a positive Sharpe before 2020. **None passed.**

| System | Sharpe, 2020 on | t | Trades | Hit rate | Average win ÷ loss | Sharpe before 2020 |
|---|---|---|---|---|---|---|
| Squeeze breakout, 3R target | 0.92 | 2.5 | 134 | 43% | 2.24 | 0.21 |
| US index dip buying | 0.54 | 1.4 | 132 | 73% | 0.58 | 0.68 |
| Multi-market trend | 0.47 | 1.3 | 253 | 28% | 3.66 | 0.22 |
| Trend, dip and pullback combined | 0.21 | 0.6 | 797 | 42% | 1.76 | 0.23 |
| Trend pullback, 2R target | 0.19 | 0.5 | 412 | 39% | 1.64 | 0.05 |
| Pairs (gold/silver, Nasdaq/US500) | −0.80 | −2.1 | 59 | 51% | 0.50 | −0.16 |

The squeeze breakout came closest. Its profit was spread over five of six markets and six of seven years, but gold made almost half of it, it was weak before 2020, and the best of six systems can look good by luck. Dropping the one losing market would have lifted its Sharpe above 1.0; that was not done, because it would mean choosing the rules after seeing the answer.

The combined system has a sizing flaw, found after the test. It sizes each part by its last 126 trading days, and the index dip system had not traded for about a year before February 2023, so it looked almost risk-free and was given about 22 times its usual size. The recorded result stays a fail. No corrected version has been tested, so it says little about whether combining the systems helps. The other five systems do not use this step.

### What the results add up to

Ten of the fourteen ideas were rejected, and this repository keeps them, because a record of what did not work is part of the evidence. The Turtle strategy's rules are locked with a fingerprint (a hash of the rules) so the forward test cannot be adjusted after the fact. It also runs on an IC Markets **demo** account through `strategies/live_turtle.py`.

Two simulator bugs were found and fixed along the way: a fill model that counted too many same-candle stops, and a trailing stop that could jump past price without triggering. Both are fixed in `strategies/turtle.py`, and the results above come from the corrected code.

One known flaw is left in: the overnight fee calculation (`swap_cost` in `strategies/quant_lab.py`) stops adding fees after four nights, so results that include swap are slightly too good. Charging every night would take about 0.003R a position off the Turtle results for gold, Brent and Bitcoin since March 2021. The code was left as it is so the published results and the locked forward tests keep the same fee calculation.

## How the repository is organised

```
gold-ontology/
├── docs/          the interactive ontology map (served as the project web page)
├── ontology/      the ontology itself and the scripts that measure and draw it
├── strategies/    Python backtests, forward tests and the demo trading bot
├── results/       reports, charts and trade lists, one folder per test
├── tradingview/   Pine Script versions of the strategies for TradingView
└── metatrader/    MetaTrader 5 indicator for the Turtle channel
```

Each folder has its own short README. To follow one test from idea to result:

| Test | Code (`strategies/`) | TradingView | Results |
|---|---|---|---|
| Ontology drivers | `ontology/measure_drivers.py` | `gold_drivers.pine` | `results/ontology/` |
| 1. Driver-pressure signal | `signal_test.py`, `mt5_test.py` | `gold_drivers.pine` | `results/test1_driver_signal/` |
| 2. Trading US data releases | `event_test.py` | | `results/test2_news_events/` |
| 3. ICT OTE + market structure shift | `backtest.py` | `ict_mss_strategy.pine`, `ict_ote_strategy.pine` | `results/test3_ict_mss/` |
| 4. ICT scalper | `ote_scalper.py` | `ict_ote_scalper.pine` | `results/test4_ict_scalper/` |
| 5. Regression channel | `regression_channel.py`, `forward_test.py` | | `results/test5_regression_channel/` |
| 6. Turtle trend following | `turtle.py`, `sweep_trend.py`, `turtle_forward.py`, `live_turtle.py` | `turtle_s2_trailing.pine` | `results/test6_turtle/` |
| 7. High-Sharpe system search | `system_lab.py`, `squeeze_breakdown.py` | | `results/test7_system_search/` |
| Explorations | `quant_lab.py`, `asia_session.py` | | `results/explorations/` |

## Running it

Python 3.11 or later on Windows (the MetaTrader 5 package is Windows-only). Run commands from the project folder:

```
pip install -r requirements.txt
py ontology/measure_drivers.py       # weekly driver data and correlations
py ontology/make_explorer.py         # rebuild the interactive map in docs/
py strategies/turtle.py markets      # Turtle backtest; needs MetaTrader 5 open and logged in
py strategies/system_lab.py selftest # check the Test 7 simulator on made-up prices (no MetaTrader needed)
```

Broker price data is not included in this repository. The scripts download it from a logged-in MetaTrader 5 terminal and cache it in `data/`.

## Data

IC Markets prices through the MetaTrader 5 Python API; FRED for yields and inflation expectations; Yahoo Finance for the dollar index, oil, Bitcoin and stocks.

## Disclaimer

A personal research project, not financial advice. Backtests overstate real results, and the strategies here are tested on demo accounts only.

Daniel Byung Soo Kim, BSc Economics, University of Westminster
