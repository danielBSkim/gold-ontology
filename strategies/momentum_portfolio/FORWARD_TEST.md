# Forward test of the intraday momentum portfolio

**Status: running in practice mode.** Rules locked on 30 December 2026. First day: 31 December 2026.

A backtest looks at the past. A forward test runs the same rules on days that haven't happened yet, so nobody can have fitted the rules to them. It is needed here because the 14 systems were picked after their 2024 to 2026 results were known. Expect worse results than the backtest.

No orders are placed at any point. `practice_bot.py` and `forward_test.py` contain no code that can trade.

## Start it

Open MetaTrader 5 and log in to the **demo** account. Then open PowerShell and paste these one at a time. The first line opens the project folder.

```powershell
cd ~\Documents\gold-ontology
```

**1. Check that every market works**

```powershell
py strategies\momentum_portfolio\practice_bot.py --check
```

**2. Start the test (once only)**

```powershell
py strategies\momentum_portfolio\forward_test.py --begin
```

This saves the start date and the locked rules. Day one is the next weekday. It can't be moved afterwards.

**3. Start the practice bot and leave the window open**

```powershell
py strategies\momentum_portfolio\practice_bot.py
```

Ctrl+C stops it. Run the same line to start it again.

## Once a week

With MetaTrader open, in a second PowerShell window:

```powershell
cd ~\Documents\gold-ontology
py strategies\momentum_portfolio\forward_test.py
```

It prints a scorecard: the verdict so far, win rate, reward to risk, average trade, total result and biggest drop next to the backtest, then each system, then whether the live bot matches.

To see what it looks like before starting, add `--try 30`. That shows the last 30 days and saves nothing.

## If the laptop is off

The scorecard reads the missed candles from MetaTrader and works out the trades, so no days are lost. Two limits:

- Run the scorecard at least once every 8 weeks, or MetaTrader's price history becomes too short to fill the gap.
- The practice bot can only record live prices while it runs. Try to have it on for most weekdays in the first three months, because that is when it is checked against the scorecard.

## The locked rules

| | |
|---|---|
| What is tested | The 14 systems in `systems.py`, all together, after costs |
| Account | A pretend £10,000. One normal day of movement against a trade costs 0.41%, or £41 |
| What is judged | The total result of each weekday (weekend Bitcoin trades count on Monday) |
| Live check | After 60 weekdays: at least 95% of the bot's trades match, and entry prices are no more than 0.02 normal days worse than the test assumes |
| Early fail | At any time: a drop of more than 15% from the best point. After 250 weekdays: t of -1 or lower |
| First decision | After 500 weekdays, about 2 years. **Pass:** a profit with t of 1.65 or more. **Fail:** no profit. Anything between waits for the last decision |
| Last decision | After 750 weekdays, about 3 years. **Pass:** a profit with t of 1.65 or more. Anything less is a fail |

t is a luck score. 1.65 means a system with no edge would score that high about 1 time in 20.

The rules and the trading code are locked with a fingerprint, `cada45c47442`. If either changes, the scorecard prints a warning.

## Why it takes so long

The marks were tried on 3,000 made-up histories, built by reshuffling blocks of the 2024 to 2026 results:

| If the systems are really... | Chance of a pass | Losing after 60 days | Losing after 250 days |
|---|---|---|---|
| as good as 2024 to 2026 | 90% | 23% | 6% |
| half as good | 42% | 38% | 23% |
| no better than luck | 7% | 56% | 52% |

So a losing first three months says very little, and so does a winning one. The first three months can only show that the bot works as designed.

## Rules for the person running it

- Don't switch off a system because it is losing, add one, or change a size. Any change starts a new test.
- Don't start again because of a bad first month.
- Report the result whether it passes or fails.
- It can run beside the Turtle demo bot. It places no orders, so the two can't affect each other.

## What gets saved

| File | Uploaded to GitHub? |
|---|---|
| `results/momentum_portfolio/forward_test/start.json`: start date and locked rules | Yes. Pushing it on the first day proves the rules came first |
| `results/momentum_portfolio/forward_test/scorecard.txt`: the latest scorecard, no prices | Yes, if you want to show progress |
| `data/momentum_portfolio/`: every trade with its prices | No, it is ignored by Git |
