# Trader's desk

A desktop app for testing trading ideas and watching markets, news and the demo bots. It runs on your own
computer, reads prices from MetaTrader 5, and can't place, change or close a trade.

- **Install it (Windows, with MetaTrader 5):** `powershell -ExecutionPolicy Bypass -File install.ps1`
- **Older versions:** [`versions/`](versions/README.md)
- **Open it:** the Trader's desk icon on the desktop, or `py desk.py`
- **Practice mode with made-up prices:** `py desk.py --demo`
- **Check the backtest engine:** `py tests/test_engine.py`

| File | What it does |
|---|---|
| `engine.py` | Rules, indicators, the simulation and the scorecard |
| `runs.py` | Runs tests, counts the versions tried, keeps the unseen years shut until you open them |
| `store.py` | Prices, results, strategies and notes on disk |
| `live.py` | Reads MetaTrader 5 and the bots' logs. Read only |
| `record.json`, `web/record.js`, `web/record/` | The Track record: every test, its numbers and pictures |
| `web/calendar.js` | The profit calendar. `live.py` reads the closed trades, `data/calendar.json` keeps the last copy |
| `news.py` | Headlines from feeds, Trading Economics and NewsNow, and the economic calendar |
| `explain.py` | The rules that say what a headline usually means for gold, Bitcoin and Brent |
| `desk.py` | The local server and the window |
| `web/` | What you see |
| `record/` | The scripts that build `record.json`. They read trade lists that are not published here |
| `screenshots/` | Pictures of the app with made-up prices and trades |

`data/` holds broker prices, results and notes. Keep it off GitHub (`.gitignore` already does).

A strategy is plain text, so it can be pasted into the Test lab:

```json
{"name": "Example", "side": "both", "atr_n": 20,
 "entry": {"type": "rules"},
 "rules": [{"a": {"ind": "ema", "n": 20}, "op": "x>", "b": {"ind": "ema", "n": 100}},
           {"a": {"ind": "rsi", "n": 14}, "op": ">", "b": {"ind": "value", "v": 50}}],
 "exits": {"stop_atr": 2, "target_r": 3, "trail_atr": 0, "breakeven_r": 0, "max_bars": 0, "flip": false, "rules": []},
 "adds": {"units": 1, "every_atr": 0.5}, "hours": [8, 18]}
```

`entry.type` is `rules` (enter at the next candle) or `break` with `bars` (enter the moment price leaves the range).
Conditions are written for buys and sells use the mirror image. The indicator names are the keys of `IND` in `engine.py`.

Charts by TradingView Lightweight Charts (Apache 2.0). Fonts: IBM Plex (OFL).
