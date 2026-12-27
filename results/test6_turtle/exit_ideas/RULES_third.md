# "Keep a third": rules for one check on years before 2023

Written 23 December 2026, before the check was run. This is a second, separate test, because none of the five ideas in RULES.md qualified. "Keep a third" was one of 12 side checks on 2023 to 2026, so its good result there (+594R against +581R) counts for nothing here.

**The exit.** The current stop, 4 ATR behind the best price, stays. In addition, once a trade has been up 8R or more, the stop never sits lower than one third of the best open profit. Stops move only at the end of an hour and never move back. Entries, adds, sizes and costs are unchanged, and every overnight fee is counted.

**The data.** Trades opened before 1 January 2023: gold from June 2018, Brent from October 2017, Bitcoin from February 2021. These years were used in earlier Turtle tests, but never for this exit.

**It passes only if**, against the current exit:
1. its total result after costs is higher,
2. its monthly Sharpe ratio is higher,
3. its total is higher in at least two of the three markets, and
4. it keeps at least 90% of the total made by trades that close at +20R or more.

If any of these is missed, it fails. It is run once, with no other settings. Silver and the Nasdaq, full history, are printed as a second look and don't decide the result.

A pass would not change either bot. The 55-hour test keeps its locked rules, and the 24-hour bot changes only if Danky asks.
