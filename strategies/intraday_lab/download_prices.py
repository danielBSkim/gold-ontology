"""Download 1-minute candles for the round 2 markets. Reads MT5 only: no orders, no account changes.
    py download_prices.py
"""
from pathlib import Path
import numpy as np, pandas as pd, MetaTrader5 as mt5
OUT = Path(__file__).resolve().parents[2] / "data" / "intraday"; OUT.mkdir(parents=True, exist_ok=True)   # broker prices: never uploaded
WANT = {"us500": ["US500", "SPX500", "US500Cash"], "us30": ["US30", "DJ30", "WS30"], "us2000": ["US2000", "RUSS2000"], "de40": ["DE40", "GER40", "DE30"],
        "stoxx50": ["STOXX50", "EU50", "EUSTX50"], "f40": ["F40", "FRA40", "FR40"], "uk100": ["UK100", "FTSE100"], "jp225": ["JP225", "JPN225"],
        "hk50": ["HK50", "HSI50"], "aus200": ["AUS200", "AU200"], "eth": ["ETHUSD"], "xti": ["XTIUSD", "USOIL", "WTI"]}

def main():
    if not mt5.initialize():
        raise SystemExit(f"Could not reach MT5: {mt5.last_error()}")
    try:
        names = [s.name for s in mt5.symbols_get()]
        for key, cands in WANT.items():
            f = OUT / f"{key}_1m.npz"
            if f.exists():
                print(key, "already saved", flush=True); continue
            sym = next((n for c in cands for n in names if n.upper() == c), None) or next((n for c in cands for n in names if n.upper().startswith(c)), None)
            if sym is None:
                print(key, "NO SYMBOL", flush=True); continue
            mt5.symbol_select(sym, True); info = mt5.symbol_info(sym); r = None
            for n in (3000000, 2000000, 1000000, 500000, 250000, 100000):
                for _ in range(3):                      # the first call often only starts MT5's own history download
                    r = mt5.copy_rates_from_pos(sym, mt5.TIMEFRAME_M1, 0, n)
                    if r is not None and len(r): break
                if r is not None and len(r): break
            if r is None or not len(r):
                print(key, sym, "NO HISTORY", mt5.last_error(), flush=True); continue
            np.savez_compressed(f, time=r["time"], open=r["open"], high=r["high"], low=r["low"], close=r["close"], spread=r["spread"].astype(np.int32),
                                volume=r["tick_volume"].astype(np.int64), point=info.point)
            t = pd.to_datetime(r["time"][[0, -1]], unit="s")
            print(key, sym, f"{len(r):,} candles, {t[0]} to {t[1]}, point {info.point}, contract {info.trade_contract_size:g}, min lot {info.volume_min:g}, "
                  f"{f.stat().st_size/1e6:.0f} MB", flush=True)
    finally:
        mt5.shutdown()

if __name__ == "__main__":
    main()
