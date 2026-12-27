"""Added AFTER the results (not in RULES.md): 24-hour minus 55-hour, redrawing the SAME weeks for both."""
import sys
from pathlib import Path
import numpy as np
P = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(P / "turtle-55h-monte-carlo"))
import monte_carlo as mc
w = []
for h in ("24h", "55h"):
    mc.XLSX = P / f"turtle-{h}-study" / f"turtle-{h}-trades-2023-2026.xlsx"
    t = mc.load(); w.append(mc.pad(t, t["r"]).sum(axis=1))
d = w[0] - w[1]
s = d[mc.draw(np.random.default_rng(mc.SEED), len(d), len(d), 4)].sum(axis=1)
print(f"24h minus 55h: real {d.sum():.0f}R; redrawn 5/50/95 {mc.q(s)}; 24h ahead in {np.mean(s>0):.1%}; weekly correlation {np.corrcoef(w)[0,1]:.2f}")
