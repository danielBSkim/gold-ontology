# Which parts of the ontology matter most to its structure?

Made by `ontology/rank_parts.py` on the market map: 122 parts, without the tested strategies and the market clock. The gold price comes first on both scores, as it should in a map built around it, so the tables leave it out and count places after it. All the scores are in `importance.csv`.

**These scores describe how the map is drawn, not how strongly anything moves gold.** A part can be central and still have no tested effect on the price.

## Best connected (PageRank)

A part scores highly when it has many links, and more so when those links come from other well-connected parts.

| Place | Part | Layer | Links | PageRank |
|---|---|---|---|---|
| 1 | Mine production | Mining and supply | 11 | 0.0277 |
| 2 | Fed policy | Drivers | 11 | 0.0215 |
| 3 | COMEX gold futures (GC) | Markets and trading | 10 | 0.0209 |
| 4 | Mining cost (AISC) | Drivers | 9 | 0.0208 |
| 5 | Central bank buying | Drivers | 8 | 0.0194 |
| 6 | Gold mining stocks (GDX, GDXJ) | Mining and supply | 7 | 0.0164 |
| 7 | Above-ground gold | Markets and trading | 6 | 0.0158 |
| 8 | Real yields | Drivers | 7 | 0.0143 |
| 9 | US dollar | Drivers | 7 | 0.0139 |
| 10 | Shanghai gold premium | Drivers | 4 | 0.0136 |

## Biggest bridges (betweenness)

The share of all shortest routes between two other parts that pass through this one.

| Place | Part | Layer | Links | Routes through it |
|---|---|---|---|---|
| 1 | Mining cost (AISC) | Drivers | 9 | 25.5% |
| 2 | Mine production | Mining and supply | 11 | 21.0% |
| 3 | COMEX gold futures (GC) | Markets and trading | 10 | 10.9% |
| 4 | Major producers | Mining and supply | 5 | 9.4% |
| 5 | Central bank buying | Drivers | 8 | 9.1% |
| 6 | Gold mining stocks (GDX, GDXJ) | Mining and supply | 7 | 8.4% |
| 7 | Jewellery demand | Drivers | 4 | 7.6% |
| 8 | Spot gold (loco London) | Markets and trading | 5 | 6.7% |
| 9 | Above-ground gold | Markets and trading | 6 | 5.6% |
| 10 | Energy costs | Drivers | 4 | 5.1% |

Mining cost depends on how much detail the map has. It comes 1st because it is a main way from the detailed mining layer to the gold price. Without that layer it comes 26th of 75.

## Following cause and effect

These two follow the arrows. The first runs PageRank backwards, to find where influence starts. The second counts how many of the 117 parts with an arrow in or out reach the gold price by a shortest route through this part (ties are shared).

| Where influence starts | Score |
|---|---|
| Diesel | 0.0280 |
| Natural gas | 0.0214 |
| Extreme weather | 0.0164 |
| Access to capital | 0.0163 |
| Drill rigs | 0.0163 |
| COMEX gold futures (GC) | 0.0163 |

| Carries the most routes to gold | Routes |
|---|---|
| Mine production | 25.0 |
| Mining cost (AISC) | 14.5 |
| Refining | 9.0 |
| Smelting | 8.0 |
| COMEX gold futures (GC) | 7.7 |
| Cyanide leaching (heap or CIL) | 7.0 |

## Central, but is there evidence?

Every driver with a direct link to the gold price, biggest bridge first.

| Driver | Bridge place | PageRank place | Direct link to gold |
|---|---|---|---|
| Mining cost (AISC) | 1 | 4 | not tested yet |
| Central bank buying | 5 | 5 | not tested yet |
| Jewellery demand | 7 | 15 | not tested yet |
| Gold ETF flows | 11 | 32 | not tested yet |
| Shanghai gold premium | 12 | 10 | not tested yet |
| Real yields | 14 | 8 | held up in the data |
| US dollar | 15 | 9 | held up in the data |
| Recession fears | 24 | 22 | tested, weak |
| COMEX inventories | 30 | 57 | not tested yet |
| Futures positioning | 31 | 35 | tested, weak |
| Inflation expectations | 33 | 30 | tested, weak |
| Bitcoin | 40 | 66 | tested, weak |
| Policy uncertainty | 46 | 60 | tested, weak |
| Stock market stress | 49 | 63 | tested, weak |
| Gold volatility | 54 | 58 | tested, weak |
| Geopolitical risk | 58 | 54 | tested, weak |
| US fiscal worries | 59 | 94 | tested, weak |
| Momentum (12-week trend) | 69 | 95 | tested, weak |
