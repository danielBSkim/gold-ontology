# Keeping more profit when a trade turns back: rules

Written 23 December 2026, before any of these exits was run.

**The problem.** In the 24-hour Turtle backtest for 2023 to 2026, 422 of 2,943 trades (14%) were up 5R or more at some point and still closed below +3R. On average they were up 7.8R and closed at -0.4R. The cause is the trailing stop: it sits 4 ATR behind the best price, which is 8R on a full position.

**What stays the same.** Entries, adds, first stop, sizes, markets, spread, commission. Only the exit changes. Every overnight fee is counted (the older code stops at four nights), for the current exit too.

**The ideas, one fixed setting each.** All stops move only at the end of an hour and never move back.

| Name | Rule |
|---|---|
| Current | Stop 4 ATR behind the best price |
| Break-even | Once price has moved 3 ATR past the first entry, the stop is never worse than the average entry price |
| Keep half | Once the trade has been up 8R, the stop never lets go of more than half the best open profit |
| Closer stop | Stop 3 ATR behind the best price, all the time |
| Sell half early | Sell two of the four units when the trade is up 8R; the rest use the current stop |
| Stall | If there is no new best price for 24 hours, the stop moves to 2 ATR behind the best price |

**Step 1: choose.** Gold, Bitcoin and Brent, trades opened 1 January 2023 to December 2026, the years where the problem was seen. An idea qualifies only if, against the current exit:
1. its total result after costs is higher, and
2. it keeps at least 90% of the total made by trades that close at +20R or more.

The qualifying idea with the highest monthly Sharpe ratio is picked. If none qualifies, nothing is picked and step 2 is not run for a winner.

**Step 2: check the pick.** On trades opened before 2023 in the same three markets (gold from June 2018, Brent from October 2017, Bitcoin from February 2021). These years were used in earlier Turtle tests, but never for these exits. The pick passes only if:
1. its total result and its monthly Sharpe are both higher than the current exit's, and
2. its total is higher in at least two of the three markets.

Silver and the Nasdaq, full history, are reported as a second look. They don't decide the result.

**Context only.** Nearby settings are run on the step 1 years to see whether a good result is a lucky number. None of them can be picked.

**Even a pass is not a change to the bot.** The 55-hour forward test keeps its locked rules, and the 24-hour bot changes only if Danky asks.
