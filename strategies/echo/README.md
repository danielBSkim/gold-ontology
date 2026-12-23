# Echo (Test 8)

The research scripts for Echo, in the order they were run. The rules, costs and results are in [`results/test8_echo/RULES.md`](../../results/test8_echo/RULES.md). They only read cached 1-minute prices and never place a trade.

| Script | What it does |
|---|---|
| `prep.py` | Lines up the five markets and splits them into design years, the 2024 check year and the sealed years from 2025 |
| `core.py`, `feat.py`, `sim.py` | Shared code: fair price, costs, features and the trade simulator |
| `ex1.py` | Does the gap to the other markets predict anything, before costs? |
| `wf.py` | Walk-forward forecasting models, after costs |
| `ex2.py` | A break-out filter built on the same idea |
| `ex3.py`, `ex4.py` | Version 1, with a stop and a target of twice the risk |
| `reh.py` | Version 1 on gold, design years and the 2024 check year |
| `mm.py` | Version 2, with resting limit orders |
| `brk.py` | The opposite of version 2: joining the jump |

Run them from this folder, `prep.py` first: `py prep.py`, then for example `py reh.py` or `py mm.py btc`. `wf.py`, `ex2.py`, `ex3.py`, `ex4.py`, `mm.py` and `brk.py` take a market: `gold`, `btc` or `brent`. They need numba and scikit-learn as well as the packages in `requirements.txt`, and the 1-minute price files that the Turtle scripts save in `data/`. `prep.py` writes price files to `work/`, which stays out of the repository.
