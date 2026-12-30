# Questions the ontology can answer

Made by `ontology/ask.py` from `ontology/gold_ontology.ttl`. The query for each one is in that script.

## Which links between drivers and gold have held up in the data?

| From | To | Weekly correlation |
|---|---|---|
| Fed policy | Real yields | 0.6 |
| US dollar | Gold price | -0.43 |
| Real yields | Gold price | -0.35 |
| Fed policy | US dollar | 0.26 |

## Which drivers are said to move gold directly but have never been tested?

| Driver |
|---|
| COMEX inventories |
| Central bank buying |
| Gold ETF flows |
| Jewellery demand |
| Mining cost (AISC) |
| Shanghai gold premium |

## Which news reaches gold through a link that held up in the data?

| News | Through |
|---|---|
| Fed interest-rate decision (FOMC) | Real yields |
| Fed interest-rate decision (FOMC) | US dollar |
| Fed speeches and meeting minutes | Real yields |
| Tariffs and trade wars | US dollar |
| US debt, deficits and credit downgrades | Real yields |
| US growth data (ISM surveys, retail sales, GDP, JOLTS, consumer sentiment) | US dollar |
| US inflation data (CPI, PCE, PPI) | Real yields |
| US inflation data (CPI, PCE, PPI) | US dollar |
| US jobs data (payrolls, unemployment, jobless claims) | US dollar |

## Which drivers have the most strategies been built on, and how many of those were rejected?

| Driver | Strategies | Rejected |
|---|---|---|
| Momentum (12-week trend) | 13 | 8 |
| Gold volatility | 11 | 7 |
| Stock market stress | 8 | 7 |
| Bitcoin | 7 | 5 |
| Energy costs | 6 | 5 |
| US dollar | 4 | 2 |
| Fed policy | 1 | 1 |
| Futures positioning | 1 | 0 |
| Real yields | 1 | 1 |
| Shanghai gold premium | 1 | 1 |

## Which driver links held up, but have only been used by strategies that were rejected?

| Driver |
|---|
| Fed policy |
| Real yields |

## Who trades each gold product?

| Product | Traded by |
|---|---|
| COMEX gold futures (GC) | Bullion banks, Hedge funds and trend followers, Major producers |
| Gold ETFs (GLD and others) | ETF investors, Retail traders |
| Good Delivery bars (about 400 oz) | Central banks |
| Kilobars (1 kg) | Bar and coin buyers |
| Micro gold futures (MGC) | Retail traders |
| Spot gold (loco London) | Bullion banks |
| XAUUSD CFD | Retail traders |

## What does mining need that is made from natural gas or steel, at any number of steps?

| Item | Made from |
|---|---|
| Ammonia | Natural gas |
| Cyanide | Natural gas |
| Explosives | Natural gas |
| Grinding media (steel balls) | Steel |
| Grinding mills (SAG and ball) | Steel |
| Haul trucks | Steel |

## How does a shock reach the gold price?

The shortest route from each starting point. The label after each step is its evidence: "described" means how the industry works, not a tested price effect.

- Natural gas → Cyanide (described) → Mining cost (AISC) (described) → Gold price (untested)
- Extreme weather → Mine production (described) → Gold price (described)
- War, attacks and military escalation → Central bank buying (untested) → Gold price (untested)
- Fed interest-rate decision (FOMC) → Real yields (measured) → Gold price (measured)
- ETF investors → ETF share creation (described) → Gold ETF flows (described) → Gold price (untested)
- India's budget and gold import duty → India import duty (untested) → Jewellery demand (untested) → Gold price (untested)
