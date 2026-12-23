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
| `echo/` | 8 | The research scripts for Echo, a one-minute reversal idea (own README) |

Each script's opening comment lists its commands. Run them from the project folder, for example `py strategies/turtle.py markets`. Results go to `results/<test>/`.
