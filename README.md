# Gold market ontology and trading research

A structured model of what moves the gold price, built in Python, with every link labelled by its evidence: tested on real market data, or marked as untested. On top of it sit eighteen trading strategies, each tested on IC Markets broker prices with real spreads, commissions and overnight fees.

**[Open the interactive ontology map →](https://danielbskim.github.io/gold-ontology/)** · **[Explore the full knowledge graph →](https://danielbskim.github.io/gold-ontology/graph.html)**

## Academic paper

**Intraday momentum across markets** (December 2026): a search for day-trading systems on 24 markets, tested on later years, against randomised prices and at higher costs.

**[Read the paper →](results/momentum_portfolio/README.md)** · **[Download the PDF →](results/momentum_portfolio/momentum_portfolio.pdf)**

## The ontology map

![The ontology map: news types push economic drivers, drivers push the gold price, and tested strategies sit on the right](docs/ontology_map.png)

## What it is

The ontology (`ontology/gold_ontology.yaml`) describes the gold market in layers:

| Layer | What it holds |
|---|---|
| Drivers | 24 economic forces on gold (real yields, the US dollar, central bank buying, ETF flows, mining costs and more), each with its mechanism and a data source |
| Relationships | 28 links between drivers and gold, each labelled with what the data showed: confirmed, weak, contradicted or not yet tested |
| News | 18 types of news (US inflation data, Fed decisions, geopolitical shocks, India's budget and more), the drivers each one pushes, and six rules about how gold reacts |
| Mining and supply | 46 parts of the supply chain and 71 links, from mining companies down to the materials their equipment is made of |
| Markets | How gold is traded: 33 products, venues, participants and mechanisms (futures, spot, CFDs, ETFs) and the 62 links between them, with published sources |
| Market clock | Trading sessions and US data release times in UK time, with measured gold reactions |
| Strategies | Eighteen trading ideas, what each one was built on, how it was tested and what happened |
| Execution | Broker costs, leverage and contract details for IC Markets |

Both web pages are generated from the YAML, so the pages and the model never disagree.

### A knowledge graph you can query

All the layers join into one graph of 146 connected things and 284 links. It is also saved in RDF, the standard format for knowledge graphs (`ontology/gold_ontology.ttl`), and checked against written rules (SHACL, in `ontology/shapes.ttl`) each time it is built. `ontology/ask.py` answers questions in SPARQL, such as which news reaches gold through a link that held up in the data. The answers are in [`results/ontology/questions.md`](results/ontology/questions.md). It can also trace a shock step by step:

```
py ontology/ask.py trace natural_gas
Natural gas → Cyanide (described) → Mining cost (AISC) (described) → Gold price (untested)
```

![The knowledge graph: mining on the left, news at the top, drivers around the gold price, markets and strategies on the right](docs/knowledge_graph.png)

### Which parts hold the map together?

`ontology/rank_parts.py` ranks the 122 parts of the market map (everything except the tested strategies and the market clock) in two ways. PageRank finds the best connected parts, and betweenness finds the bridges that other parts are linked through. After the gold price itself:

| | Best connected (PageRank) | Biggest bridges (share of shortest routes) |
|---|---|---|
| 1 | Mine production | Mining cost (25.5%) |
| 2 | Fed policy | Mine production (21.0%) |
| 3 | COMEX gold futures | COMEX gold futures (10.9%) |
| 4 | Mining cost | Major producers (9.4%) |
| 5 | Central bank buying | Central bank buying (9.1%) |

These scores describe how the map is drawn, not how strongly anything moves gold. Mining cost ranks so highly partly because the mining layer is so detailed: without that layer it drops to 26th of 75 as a bridge. The ranking is still useful for choosing what to test next, because the five biggest bridges among the drivers linked directly to gold (mining cost, central bank buying, jewellery demand, ETF flows and the Shanghai premium) have not been tested yet, while real yields and the dollar have. The full tables are in [`importance.md`](results/ontology/importance.md), and the graph page can size its circles by either score.

## Main findings

- **The US dollar and real yields are the links that held.** Weekly correlation with gold since 2010 is −0.43 for the dollar index and −0.35 for 10-year real yields. The real-yield link roughly halved after 2022. With six drivers tested together, these are the only two that still matter on their own, and the six explain about 25% of gold's weekly moves.
- **One textbook link found no support.** Rising US fiscal worries were expected to lift gold. The weekly correlation has the opposite sign (−0.24), but that is because the measure moves with real yields. Once those are accounted for, there is no link either way (+0.09, t +0.9). Versions before 0.7 called this link contradicted.
- **Four more popular explanations did not pass.** War risk, policy uncertainty and gold volatility barely moved with gold from week to week (+0.06, +0.03 and −0.03), and crowded hedge fund positions did not forecast a pullback. The rules were fixed before the data was tested. War risk came closest (t +1.8).
- **Gold prices news in about five minutes.** After big US releases, gold moved $6.72 to $12.14 in the first 5 minutes, against $0.95 to $2.14 at the same time on quiet days. After that, the direction was close to a coin flip: none of 144 follow-or-fade rules held up on unseen data.

## Strategy results

Every strategy was tested out of sample, on years or months kept apart from the rest. Results are after costs, in R (multiples of the amount risked per trade) unless stated.

| Test | Strategy | Result | Status |
|---|---|---|---|
| 1 | Driver-pressure signal | −$0.23/oz a trade on the unseen half (t −0.1) | Rejected |
| 2 | Trading US data releases | −$1.69/oz a trade on the unseen half (t −0.5) | Rejected |
| 3 | ICT price action (OTE + market structure shift) | Lost 0.25R a trade on the unseen years 2017 to 2019 (26 trades); +0.34R over all 79 trades (t +1.6) | Not proven |
| 4 | ICT scalper, 1- and 3-minute charts | −0.26R a trade over 28,581 trades (t −12) | Rejected |
| – | 12-hour regression forecast | No forecasting skill (information coefficient −0.02) | Rejected |
| – | Asia-session drift | −0.31 basis points a night after costs (t −0.9) | Rejected |
| 5 | Regression-channel mean reversion | −0.04R a trade, gold hourly (t −0.6) | In a locked forward test |
| 6 | Turtle trend following, hourly | +0.16R a position across four markets (t +2.0) | In a locked forward test |
| 7 | Squeeze breakout, daily, six markets | Sharpe 0.92 from 2020 (t +2.5), 0.21 before | Not proven |
| 7 | Five other daily systems | Sharpe −0.80 to 0.54 from 2020 | Rejected |
| – | Open Drive, best of 231 intraday tests | Sharpe 0.73 on the unseen 2025 and 2026 (t +1.0) | Rejected |
| 8 | Echo, one-minute cross-market reversal | −0.02R a trade on gold in the 2024 check year (Sharpe −0.51) | Rejected |
| 9 | Candle continuation, 1-minute to 1-hour | −0.28R a trade on real ticks with 1-minute candles (t −13.6); −0.02R on 1-hour candles (t −1.8) | Rejected |
| 10 | Intraday momentum portfolio, 18 systems on 13 markets | Sharpe 1.29 from 2024 to 2026 (t +2.3), 2.42 in the years that chose it | Not proven, in a locked forward test from 31 December 2026 |

### Test 6 follow-up: a 24-hour breakout instead of 55

The Turtle rules buy or sell when price breaks its highest or lowest level of the last 55 hours. This test changed that to 24 hours and nothing else, on gold, Bitcoin and Brent from March 2021 to December 2026, after costs. The rule for calling 24 hours better was written down first: it had to win on average result, profit factor and Sharpe ratio, and on average result in both halves of the period. **It won all but the last one, so it is not shown to be better.**

| | 24 hours | 55 hours |
|---|---|---|
| Positions | 4,250 | 3,150 |
| Win rate | 20.2% | 19.3% |
| Average result | +0.18R | +0.14R |
| Average result, March 2021 to 2023 | +0.14R | +0.02R |
| Average result, 2024 on | +0.22R | +0.25R |
| Sharpe ratio (monthly) | 1.04 | 0.62 |
| Largest drawdown | 139R | 164R |

Entries of 36 and 80 hours also beat 55, so nothing points to 24 in particular. With the wider spreads assumed in Test 7, the averages fall to +0.08R and +0.03R, too small to rule out luck. The locked forward test keeps its 55-hour rule. The full tables are in [`turtle_entry_hours_report.txt`](results/test6_turtle/turtle_entry_hours_report.txt). An illustrated study of the 24-hour trades from 2023 to 2026 is in [`turtle_24h_trades`](results/test6_turtle/turtle_24h_trades/README.md). The same study of the 55-hour trades is in [`turtle_55h_trades`](results/test6_turtle/turtle_55h_trades/README.md).

The same rules were also tried on the Nasdaq. From March 2021 it made +0.15R a position after costs (t +0.8), but it lost money in 2025 and 2026. The demo bot now trades gold, Bitcoin and Brent only.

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

For the same reason, a version on gold, Bitcoin and Brent only is shown here as hindsight, not as a pass. Its Sharpe was 1.17 from 2020 on 63 trades, and 0.38 before 2020. On those three markets, for trades opened from March 2021, it compares with the Turtle like this:

| | Squeeze breakout | Turtle, 55 hours |
|---|---|---|
| Trades | 54 | 3,150 |
| Win rate | 40.7% | 19.3% |
| Average win ÷ loss | 2.79 | 4.55 |
| Profit factor | 1.92 | 1.09 |
| Sharpe ratio (monthly) | 0.85 | 0.62 |
| t | 2.1 | 1.4 |

Each column uses its own test's costs. With Test 7's higher costs the Turtle only about breaks even (profit factor 1.01). Total profit in R is left out, because a Turtle position can hold up to four units. The full tables are in [`squeeze_vs_turtle_report.txt`](results/test7_system_search/squeeze_vs_turtle_report.txt).

The combined system has a sizing flaw, found after the test. It sizes each part by its last 126 trading days, and the index dip system had not traded for about a year before February 2023, so it looked almost risk-free and was given about 22 times its usual size. The recorded result stays a fail. No corrected version has been tested, so it says little about whether combining the systems helps. The other five systems do not use this step.

### Test 8: Echo, a one-minute reversal idea

Echo estimates every minute where gold, Bitcoin or Brent should be from what the other markets just did, and bets that a jump nothing else confirms will reverse. It was designed on 2018 to 2023 and checked on 2024.

- **The effect was there before costs.** On gold it made +0.104R a trade from 2018 to 2023 (t +6.3), which fell to +0.029R after costs. That was the best of many versions tried, so it flatters the idea.
- **It failed the check year.** Gold lost 0.017R a trade in 2024 after costs (Sharpe −0.51). Bitcoin and Brent lost heavily in the design years, and a second version using limit orders lost in all 12 settings on every market.

Data from 2025 onwards was never opened for this idea, though Test 9 has since used gold's. The rules, costs and results are in [`RULES.md`](results/test8_echo/RULES.md), and the research scripts are in [`strategies/echo/`](strategies/echo/).

### Test 9: candle continuation

When gold moves $0.20 from a new candle's open, this idea joins the move with a $0.50 stop, moves the stop to break-even once the trade is 1R in profit, then trails 1R behind the best price. It was also tried with a stop of one average candle, on candles from 1 minute to 1 hour. The rules were written down before each version was run. **Every version failed.**

| Average result a trade, after costs | 2018 to 2023 | 2024 | 2025 to 18 Dec 2026 |
|---|---|---|---|
| 1-minute candles, $0.50 stop | −0.17R | −0.06R | +0.60R (false) |
| 5-minute candles, $0.50 stop | −0.18R | −0.06R | +0.54R (false) |
| 15-minute candles, $0.50 stop | −0.17R | −0.03R | +0.65R (false) |
| 5-minute candles, average-candle stop | −0.15R | −0.07R | −0.01R |
| 15-minute candles, average-candle stop | −0.08R | −0.02R | 0.00R |
| 1-hour candles, average-candle stop | −0.04R | 0.00R | +0.02R |

- **The big profits were not real.** A candle does not say which of its prices came first, and by 2025 gold's normal minute was several times bigger than the $0.50 stop. Random prices with the same candle sizes also showed +0.25R to +0.33R.
- **Real ticks settled it.** On four weeks of IC Markets ticks from 2026, with orders filled 250 milliseconds late, all nine versions with the $0.50 stop lost between 0.28R and 0.39R a trade. MT5 had no ticks for 2025.
- **The 1-hour version came closest and still lost:** −0.02R a trade over 12,205 trades (t −1.8).

A related version, a breakout of the first 15 minutes after the London and New York opens, also failed (−0.01R in 2018 to 2023, −0.07R in 2024). The rules and results are in [`results/test9_candle_continuation/`](results/test9_candle_continuation/README.md), and the code is in [`strategies/candle_continuation/`](strategies/candle_continuation/).

### Intraday search: 231 tests, then 22 more

30 kinds of intraday idea were tried on gold, silver, Brent, Bitcoin and the Nasdaq, 231 tests in all, with the settings averaged instead of picked. The three that met the marks were joined into one system, "Open Drive", and opened once on 2025 and 2026. **It failed:** Sharpe 0.73 (mark 1.0) and t 1.04 (mark 2.0). The same rules on 11 new markets lost money together. Rules, results and charts are in [`results/intraday_lab/`](results/intraday_lab/README.md).

![Most intraday ideas lose to costs](results/intraday_lab/families.png)

### Test 10: an intraday momentum portfolio

A fixed procedure searched 5,774 groups of day-trading settings on 24 markets with prices from 2016 to 2023, and kept 18 systems that join a move already under way and close the same day. The list was written down before the systems' 2024 to 2026 results were opened. **[Read the paper](results/momentum_portfolio/README.md)** ([PDF](results/momentum_portfolio/momentum_portfolio.pdf)).

| All 18 systems, after costs | 2016 to 2023 (chose the systems) | 2024 to 2026 |
|---|---|---|
| Trades | 8,220 | 3,709 |
| Win rate (needed to break even) | 43% (36%) | 40% (37%) |
| Reward to risk (average win ÷ average loss) | 1.77 | 1.70 |
| Average trade | +0.16R | +0.08R |
| Profit factor | 1.32 | 1.15 |
| Return a year, at 10% volatility | 24.2% | 13.6% |
| Sharpe ratio | 2.42 | 1.29 |
| t | 7.0 | 2.3 |
| Largest drawdown | 6.2% | 11.0% |
| Profitable months | 83% | 64% |

The paper has the same table for each of the 18 systems.

- **It is more than noise, but not proven.** The same search on randomised prices found 1 to 9 promising groups, against 147 in the real prices. An earlier search had already used 2025 and 2026, so those years are not a clean exam.
- **It is sensitive.** With costs 50% higher the Sharpe ratio is 0.99 (t 1.7), and one day of yen intervention made about a quarter of the profit.
- **The bot only practises.** [`practice_bot.py`](strategies/momentum_portfolio/) writes down the trades it would make and has no code that can place an order.
- **It is now in a forward test.** The rules, pass marks and length were locked before the first day, 31 December 2026. See [`FORWARD_TEST.md`](strategies/momentum_portfolio/FORWARD_TEST.md).

![Cumulative return and drawdown of the 18 systems](results/momentum_portfolio/figures/fig1_equity.png)

### Turtle follow-ups: Monte Carlo and exits

- **Is it luck?** 10,000 redrawn histories say luck alone reaches the 55-hour result 3.3% of the time and the 24-hour result 2.3%, against a limit of 2.5%. So 55 hours narrowly failed and 24 hours narrowly passed. At 1% risk a unit, both halve the account from a peak in over 90% of simulated years. See [55 hours](results/test6_turtle/monte_carlo_55h/RESULT.md) and [24 hours](results/test6_turtle/monte_carlo_24h/RESULT.md).
- **Can an exit keep more profit?** Five exits were tested and none beat the current one. A sixth, "keep a third", passed a check on the years before 2023, but by too little to rule out luck (t 0.7). See [the exit tests](results/test6_turtle/exit_ideas/RESULT.md).

### What the results add up to

Thirteen of the eighteen ideas were rejected, and this repository keeps them, because a record of what did not work is part of the evidence. The Turtle strategy's rules are locked with a fingerprint (a hash of the rules) so the forward test cannot be adjusted after the fact. On an IC Markets **demo** account, the 55-hour version ran from 21 December 2026 (`strategies/live_turtle.py`), and a 24-hour version took its place on 29 December (`strategies/live_turtle_24h.py`). The locked test works from prices, so it doesn't depend on which one is running.

Two simulator bugs were found and fixed along the way: a fill model that counted too many same-candle stops, and a trailing stop that could jump past price without triggering. Both are fixed in `strategies/turtle.py`, and the results above come from the corrected code.

One known flaw is left in: the overnight fee calculation (`swap_cost` in `strategies/quant_lab.py`) stops adding fees after four nights, so results that include swap are slightly too good. Charging every night would take about 0.003R a position off the Turtle results for gold, Brent and Bitcoin since March 2021. The code was left as it is so the published results and the locked forward tests keep the same fee calculation.

## How the repository is organised

```
gold-ontology/
├── docs/          the interactive ontology map (served as the project web page)
├── ontology/      the ontology itself and the scripts that measure and draw it
├── strategies/    Python backtests, forward tests and the demo trading bot
├── traders-desk/  a desktop app for backtests, results, news and watching the demo bots
├── results/       reports, charts and trade lists, one folder per test
├── tradingview/   Pine Script versions of the strategies for TradingView
└── metatrader/    MetaTrader 5 indicators for the 55- and 24-hour Turtle channels
```

Each folder has its own short README. To follow one test from idea to result:

| Test | Code (`strategies/`) | TradingView | Results |
|---|---|---|---|
| Ontology drivers | `ontology/measure_drivers.py`, `ontology/measure_links.py`, `ontology/measure_more_drivers.py` | `gold_drivers.pine` | `results/ontology/` |
| 1. Driver-pressure signal | `signal_test.py`, `mt5_test.py` | `gold_drivers.pine` | `results/test1_driver_signal/` |
| 2. Trading US data releases | `event_test.py` | | `results/test2_news_events/` |
| 3. ICT OTE + market structure shift | `backtest.py` | `ict_mss_strategy.pine`, `ict_ote_strategy.pine` | `results/test3_ict_mss/` |
| 4. ICT scalper | `ote_scalper.py` | `ict_ote_scalper.pine` | `results/test4_ict_scalper/` |
| 5. Regression channel | `regression_channel.py`, `forward_test.py` | | `results/test5_regression_channel/` |
| 6. Turtle trend following | `turtle.py`, `sweep_trend.py`, `turtle_entry_hours.py`, `turtle_forward.py`, `live_turtle.py`, `live_turtle_24h.py` | `turtle_s2_trailing.pine` | `results/test6_turtle/` |
| 7. High-Sharpe system search | `system_lab.py`, `squeeze_breakdown.py`, `squeeze_vs_turtle.py` | | `results/test7_system_search/` |
| 8. Echo, one-minute reversal | `echo/` | | `results/test8_echo/` |
| 9. Candle continuation | `candle_continuation/` | | `results/test9_candle_continuation/` |
| 10. Intraday momentum portfolio | `momentum_portfolio/` | | `results/momentum_portfolio/` |
| Intraday search | `intraday_lab/` | | `results/intraday_lab/` |
| Turtle Monte Carlo | `turtle_monte_carlo/` | | `results/test6_turtle/monte_carlo_55h/`, `monte_carlo_24h/` |
| Turtle exits | `turtle_exits/` | | `results/test6_turtle/exit_ideas/` |
| Explorations | `quant_lab.py`, `asia_session.py` | | `results/explorations/` |

## Trader's desk

[`traders-desk/`](traders-desk/README.md) is a Windows desktop app that brings the project together: live prices, a test lab, a ranked record of every test, a profit calendar, news and the state of the demo bots. It reads MetaTrader 5 and cannot place, change or close a trade. Older versions are in [`traders-desk/versions/`](traders-desk/versions/README.md).

![The Track record, with made-up live prices](traders-desk/screenshots/track-record.png)

## Running it

Python 3.11 or later on Windows (the MetaTrader 5 package is Windows-only). Run commands from the project folder:

```
pip install -r requirements.txt
py ontology/measure_drivers.py       # weekly driver data and correlations
py ontology/measure_links.py         # test the links between drivers, and six drivers together
py ontology/measure_more_drivers.py  # test war risk, positioning, policy uncertainty and volatility
py ontology/build.py                 # check the ontology, then rebuild the graph and both web pages
py strategies/turtle.py markets      # Turtle backtest; needs MetaTrader 5 open and logged in
py strategies/momentum_portfolio/forward_test.py --try 30   # Test 10 scorecard for the last 30 days
py strategies/system_lab.py selftest # check the Test 7 simulator on made-up prices (no MetaTrader needed)
```

Broker price data is not included in this repository. The scripts download it from a logged-in MetaTrader 5 terminal and cache it in `data/`.

## Data

IC Markets prices through the MetaTrader 5 Python API; FRED for yields and inflation expectations; Yahoo Finance for the dollar index, oil, Bitcoin and stocks; the CFTC for futures positioning; the Geopolitical Risk Index by Caldara and Iacoviello.

## Disclaimer

A personal research project, not financial advice. Backtests overstate real results, and the strategies here are tested on demo accounts only.

Daniel Byung Soo Kim, BSc Economics, University of Westminster
