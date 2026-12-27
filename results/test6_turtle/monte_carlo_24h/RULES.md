# Monte Carlo test of the 24-hour Turtle: rules (27 Dec 2026)

The rules, limits, random seed and code are the ones fixed for the 55-hour test the same day, before either was run on the
24-hour trades: see ../turtle-55h-monte-carlo/RULES.md. Nothing was changed for this system.

Input: the 2,943 backtest trades opened 1 Jan 2023 to 18 Dec 2026 (gold, Bitcoin, Brent), in R after costs.
One Bitcoin trade that closed on Sunday 1 Jan 2023 is counted in the first full week.

Already known: total +591R, t about 1.9, and without the best 30 trades the result is -406R. Not unseen data.

Run: python ../turtle-55h-monte-carlo/monte_carlo.py <24-hour trade spreadsheet> <this folder>   (then sizes.py the same way)
