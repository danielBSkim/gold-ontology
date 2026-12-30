# Strategies

All the Python for the strategy research. The scripts share code (`backtest.py` holds the common tools and `mt5_test.py` the MetaTrader 5 connection and IC Markets costs), so they live together in one folder.

| Script | Test | What it does |
|---|---|---|
| `signal_test.py`, `mt5_test.py` | 1 | Driver-pressure signal on Yahoo and IC Markets data, with real costs |
| `event_test.py` | 2 | Gold's reaction to US data releases, 144 follow-or-fade rules |
| `backtest.py` | 3 | ICT optimal trade entry with a market structure shift |
| `ote_scalper.py` | 4 | ICT scalper on 1- and 3-minute charts, plus a daily swing version |
| `quant_lab.py` | Exploration | Regression forecasts of the next 12 hours |
| `asia_session.py` | Exploration | Overnight Asia-session drift |
| `regression_channel.py`, `forward_test.py` | 5 | Regression-channel mean reversion and its locked forward test |
| `turtle.py`, `sweep_trend.py` | 6 | Turtle trend following on every timeframe, markets and trailing-stop versions |
| `turtle_entry_hours.py` | 6 | Tests a 24-hour breakout against the 55-hour one, with 36 and 80 hours for context |
| `turtle_forward.py` | 6 | Locked forward test of the best Turtle version |
| `live_turtle.py` | 6 | Trading bot for the Turtle rules; refuses to run on anything but a demo account |
| `live_turtle_24h.py` | 6 | The same bot with a 24-hour breakout; won't start while the 55-hour bot is running or has open positions |
| `system_lab.py` | 7 | Six daily systems on six markets, judged against pass marks fixed in advance |
| `squeeze_breakdown.py` | 7 | Splits the closest system's results by market, year and direction |
| `squeeze_vs_turtle.py` | 7 | Compares the squeeze breakout with the Turtle on the same dates |
| `system_lab_growth.py`, `growth_chart.py` | 7 | Growth of the six daily systems, and its chart |
| `candle_continuation/` | 9 | Candle continuation on 1-minute to 1-hour candles, its trailing stop, the tick check and the session-open breakout |
| `momentum_portfolio/` | 10 | Intraday momentum portfolio: the practice bot, which cannot place orders, the replay test and the research (own README) |
| `intraday_lab/` | Intraday search | 231 intraday tests on five markets, then the same rules on 11 more |
| `turtle_monte_carlo/` | 6 | Luck and account-risk simulations of the Turtle trades |
| `turtle_exits/` | 6 | Exits that try to keep more profit when a trade turns back. `first_exit_test.py` is an earlier attempt with no recorded result |
| `turtle_study/` | 6 | Exports and draws the trades in the two illustrated studies |
| `first_versions/` | 6, 7 | Early versions of the 24-hour Turtle test and bot, kept for the record and replaced by the scripts above |
| `echo/` | 8 | The research scripts for Echo, a one-minute reversal idea (own README) |

Each script's opening comment lists its commands. Run them from the project folder, for example `py strategies/turtle.py markets`. Results go to `results/<test>/`.

The research folders (`candle_continuation/`, `intraday_lab/`, `turtle_*`) are kept as they were used, with only file locations updated. Some steps read price files, trade lists or files saved by an earlier step that are not published here, so they do not all run from a fresh copy.
