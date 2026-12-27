# Session-open breakout on gold: rules written 23 December 2026, before any result

Follows Danky's one-minute candle continuation idea (failed on costs). Kept: 1-minute entries, 0.1% risk a trade, target of
3 times the stop, joining a move. Changed: the trigger and the stop.

**Main version (M)**
- Range: the high and low of the first 15 one-minute candles after 08:00 London time, and after 09:30 New York time.
- For the next 2 hours, buy the moment price goes above the range, sell the moment it goes below.
  If a candle opens beyond the edge, the fill is that open.
- Stop: the other side of the range. Target: 3 times the entry-to-stop distance.
- At most one buy and one sell a session, and one trade open at a time. Anything open at 20:40 UK time is closed.
- Skip the session if the range is smaller than 10 times that minute's cost, so costs are at most about 10% of the risk.

**Two alternatives, fixed now**
- **K**: as M, but wait for a 1-minute candle to close beyond the range, then enter at the next open.
- **W**: as M, with a 30-minute range.

**Costs, round trip:** recorded spread (at least $0.05/oz) + $0.07 commission + $0.03 slippage. Also shown with costs 50% higher.

**Data:** design July 2018 to 2023, check year 2024 (already used by two earlier tests). 2025 onwards stays sealed, and is opened
only for one version that passes. Nothing is tuned, so the design years are a real test too.

**Unclear candles:** if one candle touches both sides, or a stop and a target, the worst case is assumed. The best case is also shown.

**Pass marks, worst case, after costs**
- Design years: average result above 0 and t at least 2.4 (stricter than 2.0, because ten versions have now been tried).
- Check year: average result above 0, and Sharpe at least 1.0.
- Average win / average loss at least 1.5, and still profitable in both periods with costs 50% higher.

## Result, 23 December 2026: FAIL, 2025 onwards not opened
Worst case, after costs: M -0.011R (design), -0.067R (2024). K -0.019R, -0.078R. W +0.036R (t 1.3), -0.033R.
About 2 trades a day. No version passed in either period. The trailing stop on M is in TRAILING_RULES.md.
