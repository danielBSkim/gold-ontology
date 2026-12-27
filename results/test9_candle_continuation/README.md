# Test 9: candle continuation

Every version failed. The rules in each file were written before its results.

| Rules and result | Numbers |
|---|---|
| [1-minute candles](RULES.md) | `results.csv` |
| [Trailing stop](TRAILING_RULES.md) | `trailing_results.csv` |
| [5 and 15-minute candles, then 2025 and 2026](TIMEFRAME_RULES.md) | `timeframe_results.csv`, `final_timeframe_results.csv`, `final_1min_results.csv` |
| [Tick-by-tick check](TICK_RULES.md) | `tick_results.csv` |
| [1-hour candles](HOUR_RULES.md) | `hour_results.csv` |
| [Session-open breakout](SESSION_BREAKOUT_RULES.md) | `session_breakout_results.csv` |

The code is in `strategies/candle_continuation/`.

![The entry rules, on made-up prices](rules-illustrated.png)

![The trailing stop, on made-up prices](trailing-illustrated.png)
