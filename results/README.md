# Results

One folder per test, written by the scripts in `strategies/` and `ontology/`. Each holds a plain-text report (`*_report.txt`), the trade list (`*_trades.csv`) and, where there is one, an equity chart (`*.png`).

| Folder | Test |
|---|---|
| `ontology/` | Weekly correlation of each driver with gold, tests of the links between drivers, a joint test of six drivers, the questions the knowledge graph answers, and a ranking of its parts (`importance.md`) |
| `test1_driver_signal/` | Driver-pressure signal |
| `test2_news_events/` | Trading US data releases |
| `test3_ict_mss/` | ICT OTE + market structure shift |
| `test4_ict_scalper/` | ICT scalper (gold and US100, minute and daily) |
| `test5_regression_channel/` | Regression channel (created when the script runs) |
| `test6_turtle/` | Turtle trend following: the 24-hour against 55-hour entry test, illustrated trades, Monte Carlo (`monte_carlo_55h/`, `monte_carlo_24h/`) and exits (`exit_ideas/`) |
| `test7_system_search/` | Six daily systems: the fixed rules (`RULES.md`), results table, squeeze breakout breakdown and its comparison with the Turtle, with charts |
| `test8_echo/` | Echo, a one-minute reversal idea: the fixed rules and recorded results (`RULES.md`) |
| `test9_candle_continuation/` | Candle continuation and the session-open breakout: rules, results and drawings |
| `momentum_portfolio/` | Test 10, the intraday momentum portfolio: the paper (web page and PDF) and its figures |
| `intraday_lab/` | The intraday search: 231 tests, the "Open Drive" system and 11 more markets |
| `explorations/` | Regression forecast and Asia-session drift |

The demo bot's own log and state files are kept out of the repository.
