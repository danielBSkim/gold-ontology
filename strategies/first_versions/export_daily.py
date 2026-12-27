"""Export daily price history and trading costs from MetaTrader 5.

Read-only: this script never sends, changes or closes an order.
Run from this folder with:  py export_daily.py
"""
import json
import sys
import time
from pathlib import Path

import MetaTrader5 as mt5
import numpy as np
import pandas as pd

MARKETS = {
    "gold": "XAUUSD",
    "silver": "XAGUSD",
    "brent": "XBRUSD",
    "btc": "BTCUSD",
    "us500": "US500",
    "us100": "USTEC",
}
COMMISSION_MARKETS = {"gold", "silver"}  # 7 USD per lot, round trip
BARS = 10000
OUT = Path(__file__).resolve().parents[2] / "data" / "daily"


def load_rates(symbol):
    """Ask until the bar count settles, because MT5 downloads history on demand."""
    previous = -1
    rates = None
    for _ in range(10):
        rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_D1, 0, BARS)
        count = 0 if rates is None else len(rates)
        if count > 0 and count == previous:
            break
        previous = count
        time.sleep(1)
    return rates


def main():
    if not mt5.initialize():
        sys.exit(f"Could not attach to MetaTrader 5: {mt5.last_error()}")
    failed = []
    costs = {}
    try:
        OUT.mkdir(exist_ok=True)
        for name, symbol in MARKETS.items():
            if not mt5.symbol_select(symbol, True):
                print(f"{name}: {symbol} not available: {mt5.last_error()}")
                failed.append(name)
                continue
            rates = load_rates(symbol)
            info = mt5.symbol_info(symbol)
            if rates is None or len(rates) < 2 or info is None:
                print(f"{name}: no data for {symbol}: {mt5.last_error()}")
                failed.append(name)
                continue

            df = pd.DataFrame(rates)
            df["date"] = pd.to_datetime(df["time"], unit="s").dt.strftime("%Y-%m-%d")
            dropped = df["date"].iloc[-1]
            df = df.iloc[:-1]  # the last candle is still forming
            df[["date", "open", "high", "low", "close"]].to_csv(
                OUT / f"{name}.csv", index=False
            )

            price = float(df["close"].iloc[-1])
            spreads = df["spread"].tail(500)
            spreads = spreads[spreads > 0]
            spread = float(np.median(spreads)) if len(spreads) else None
            round_trip = None
            if spread is not None:
                round_trip = 2 * spread * info.point / price
                if name in COMMISSION_MARKETS:
                    round_trip += 7 / (info.trade_contract_size * price)
            costs[name] = {
                "round_trip": round_trip,
                "swap_mode": info.swap_mode,
                "swap_long": info.swap_long,
                "swap_short": info.swap_short,
                "point": info.point,
                "price": price,
            }
            print(
                f"{name:7}{symbol:8}{len(df):6} days  {df['date'].iloc[0]} to "
                f"{df['date'].iloc[-1]}  (dropped {dropped})  median spread "
                f"{spread} points from {len(spreads)} days"
            )
        (OUT / "costs.json").write_text(json.dumps(costs, indent=2), encoding="utf-8")
    finally:
        mt5.shutdown()
    if failed:
        sys.exit(f"Failed: {', '.join(failed)}")
    print("Done.")


if __name__ == "__main__":
    main()
