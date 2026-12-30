# Intraday momentum portfolio

Code for the paper in [`results/momentum_portfolio`](../../results/momentum_portfolio): 14 day-trading systems that join a move already under way and close the same day.

**The bot only practises. It contains no code that can place an order.** It reads prices from MetaTrader 5, decides what it would trade and writes that down.

**The forward test is locked and ready, but not started.** [`FORWARD_TEST.md`](FORWARD_TEST.md) has the rules, the pass marks and the steps to start it.

## Files

| File | What it does |
|---|---|
| `systems.py` | The rules, written once and used by both programs below. Takes one 5-minute candle at a time. |
| `practice_bot.py` | Runs the systems live in practice mode, checks lot sizes, or replays recent days. |
| `forward_test.py` | The forward test: locked rules, start date and a scorecard against the backtest. |
| `replay.py` | Feeds years of stored candles through the same rules, to compare with the backtest. |
| `research/` | The search, the control with randomised prices, the independent rewrite, the statistics and the figures. |

## Running it

Open MetaTrader 5 and log in, then run one of these in PowerShell:

```powershell
py practice_bot.py --check        # does every market work, and do the broker's smallest sizes fit?
py practice_bot.py --replay 30    # what would the last 30 days have looked like?
py practice_bot.py                # run live in practice mode; Ctrl+C stops it
py forward_test.py --try 30       # the forward-test scorecard for the last 30 days, as a trial
```

Practice trades are saved in `data/momentum_portfolio/`, which is not uploaded.

## Research order

`merge_prices.py`, `select_systems.py choose`, `select_systems.py show`, `portfolio.py`, `report_stats.py`, `overall_tables.py`, `figures.py`. `placebo.py` repeats the selection on randomised prices, and `verify.py` rebuilds four systems from scratch. `core.py`, `signals.py`, `families.py` and `grouping.py` are the engine. These scripts expect broker price files in the folder named by `MOMENTUM_WORK`. The files are not included because the data belongs to the broker.
