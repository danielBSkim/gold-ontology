"""Ranks the parts of the ontology with PageRank and betweenness centrality.

    py ontology/rank_parts.py

PageRank asks: how well connected is this part, counting a link from a well-connected part for more?
Betweenness asks: how often is this part on the shortest route between two others, so how much of a bridge is it?

Both are worked out on the market map: every part and link except the tested strategies and the market
clock, because adding another strategy should not change what looks important in the gold market. Links
count in both directions. The other columns follow the arrows of cause and effect instead.

The scores describe how the map is drawn, not how strongly anything moves the gold price.
Saves results/ontology/importance.csv and importance.md.
"""

import csv
import sys

import networkx as nx

from graph import LAYERS, ROOT, influence_graph, load, nodes_and_links

OUT = ROOT / "results" / "ontology"
LEFT_OUT = ("strategies", "clock")
EVIDENCE = {"measured": "held up in the data", "weak": "tested, weak", "contradicted": "contradicted", "untested": "not tested yet"}


def market_map(nodes, links, without=()):
    keep = {n["id"] for n in nodes if n["layer"] not in LEFT_OUT + tuple(without)}
    return nx.Graph((e["from"], e["to"]) for e in links if e["from"] in keep and e["to"] in keep)


def places(scores):
    """1 for the highest score after the gold price, which is always first and gets 0. Equal scores share a place."""
    rounded = {k: round(v, 10) for k, v in scores.items()}
    order = sorted((v for k, v in rounded.items() if k != "gold_price"), reverse=True)
    return {k: 0 if k == "gold_price" else order.index(v) + 1 for k, v in rounded.items()}


def rank(d):
    """One row for each part of the market map, highest PageRank first."""
    nodes, links = nodes_and_links(d)
    g = market_map(nodes, links)
    pagerank, betweenness = nx.pagerank(g), nx.betweenness_centrality(g)

    arrows = nx.DiGraph(influence_graph(d))
    arrows.remove_nodes_from([n for n in list(arrows) if n not in g or arrows.degree(n) == 0])
    receives, sends = nx.pagerank(arrows), nx.pagerank(arrows.reverse())
    carries = nx.betweenness_centrality_subset(arrows, list(arrows), ["gold_price"])

    evidence = {e["from"]: e["status"] for e in links if e["type"] == "influences" and e["to"] == "gold_price"}
    p, b = places(pagerank), places(betweenness)
    rows = [{"id": n["id"], "label": n["label"], "layer": n["layer"], "links": g.degree(n["id"]),
             "pagerank": pagerank[n["id"]], "pagerank_place": p[n["id"]],
             "betweenness": betweenness[n["id"]], "betweenness_place": b[n["id"]],
             "influence_received": receives.get(n["id"]), "influence_sent": sends.get(n["id"]),
             "routes_to_gold_carried": carries.get(n["id"]), "direct_link_to_gold": evidence.get(n["id"], "")}
            for n in nodes if n["id"] in g]
    return sorted(rows, key=lambda r: (r["pagerank_place"], r["label"]))


def report(d, rows):
    nodes, links = nodes_and_links(d)
    without_mining = market_map(nodes, links, without=("mining",))
    cost_place = places(nx.betweenness_centrality(without_mining))["mining_cost"]
    cost = next(r for r in rows if r["id"] == "mining_cost")
    others = [r for r in rows if r["id"] != "gold_price"]
    routes = sum(r["routes_to_gold_carried"] is not None for r in others)

    def table(head, body):
        return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in body] + [""]

    def top(key, n):
        return sorted((r for r in others if r[key] is not None), key=lambda r: (-round(r[key], 10), r["label"]))[:n]

    direct = sorted((r for r in rows if r["direct_link_to_gold"]), key=lambda r: r["betweenness_place"])
    out = ["# Which parts of the ontology matter most to its structure?", "",
           f"Made by `ontology/rank_parts.py` on the market map: {len(rows)} parts, without the tested strategies and the "
           "market clock. The gold price comes first on both scores, as it should in a map built around it, so the tables "
           "leave it out and count places after it. All the scores are in `importance.csv`.", "",
           "**These scores describe how the map is drawn, not how strongly anything moves gold.** A part can be central and still "
           "have no tested effect on the price.", "",
           "## Best connected (PageRank)", "",
           "A part scores highly when it has many links, and more so when those links come from other well-connected parts.", ""]
    out += table(["Place", "Part", "Layer", "Links", "PageRank"],
                 [(r["pagerank_place"], r["label"], LAYERS[r["layer"]], r["links"], f"{r['pagerank']:.4f}") for r in top("pagerank", 10)])
    out += ["## Biggest bridges (betweenness)", "",
            "The share of all shortest routes between two other parts that pass through this one.", ""]
    out += table(["Place", "Part", "Layer", "Links", "Routes through it"],
                 [(r["betweenness_place"], r["label"], LAYERS[r["layer"]], r["links"], f"{r['betweenness']:.1%}") for r in top("betweenness", 10)])
    out += [f"Mining cost depends on how much detail the map has. It comes {ordinal(cost['betweenness_place'])} because it is a main way "
            f"from the detailed mining layer to the gold price. Without that layer it comes {ordinal(cost_place)} of {len(without_mining) - 1}.", "",
            "## Following cause and effect", "",
            "These two follow the arrows. The first runs PageRank backwards, to find where influence starts. The second counts how many "
            f"of the {routes} parts with an arrow in or out reach the gold price by a shortest route through this part (ties are shared).", ""]
    out += table(["Where influence starts", "Score"], [(r["label"], f"{r['influence_sent']:.4f}") for r in top("influence_sent", 6)])
    out += table(["Carries the most routes to gold", "Routes"], [(r["label"], f"{r['routes_to_gold_carried']:.1f}") for r in top("routes_to_gold_carried", 6)])
    out += ["## Central, but is there evidence?", "",
            "Every driver with a direct link to the gold price, biggest bridge first.", ""]
    out += table(["Driver", "Bridge place", "PageRank place", "Direct link to gold"],
                 [(r["label"], r["betweenness_place"], r["pagerank_place"], EVIDENCE[r["direct_link_to_gold"]]) for r in direct])
    return "\n".join(out)


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def main():
    d = load()
    rows = rank(d)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "importance.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows({k: f"{v:.6f}" if isinstance(v, float) else v for k, v in r.items()} for r in rows)
    text = report(d, rows)
    (OUT / "importance.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
