"""Builds the two web pages in docs/ from gold_ontology.yaml.

    docs/index.html   the main map: news, drivers, strategies and test results
    docs/graph.html   the full knowledge graph, including mining and markets

Run after editing the ontology:
    py ontology/make_explorer.py
"""

import csv
import json
from pathlib import Path

import networkx as nx
import numpy as np
import yaml

from graph import LAYERS, nodes_and_links
from rank_parts import rank

HERE = Path(__file__).resolve().parent      # ontology/
ROOT = HERE.parent                          # the project folder


def build(yaml_path=HERE / "gold_ontology.yaml",
          corr_path=ROOT / "results" / "ontology" / "driver_correlations.csv",
          template=HERE / "explorer_template.html", out=ROOT / "docs" / "index.html"):
    d = yaml.safe_load(Path(yaml_path).read_text(encoding="utf-8"))
    correlations = []
    if Path(corr_path).exists():
        for r in csv.DictReader(open(corr_path, encoding="utf-8")):
            correlations.append({"driver": r["driver"], "expected": r["expected"], "corr": float(r["corr_full"]),
                                 "before2022": float(r["corr_2010_2021"]), "since2022": float(r["corr_2022_on"]),
                                 "verdict": r["verdict_full"]})
    more_path = Path(corr_path).with_name("more_drivers.csv")
    if more_path.exists():
        names = {x["id"]: x["label"] for x in d["drivers"]}
        for r in csv.DictReader(open(more_path, encoding="utf-8")):
            if r["compared_with"] == "same week":
                correlations.append({"driver": names[r["from"]], "expected": r["claimed_sign"], "corr": float(r["corr_2010_on"]),
                                     "before2022": float(r["corr_2010_2021"]), "since2022": float(r["corr_2022_on"]), "verdict": "weak / no link"})
    # A driver whose link disappears once the others are held still has no effect of its own
    joint_path = Path(corr_path).with_name("joint_test.csv")
    if joint_path.exists():
        joint = {r["driver"]: float(r["t"]) for r in csv.DictReader(open(joint_path, encoding="utf-8")) if r["period"] == "2010_on"}
        ids = {x["label"]: x["id"] for x in d["drivers"]}
        for c in correlations:
            c["explained"] = c["verdict"] == "CONTRADICTED" and abs(joint.get(ids[c["driver"]], 9)) < 2
    correlations.sort(key=lambda c: -abs(c["corr"]))
    data = {
        "categories": d["categories"],
        "drivers": d["drivers"],
        "relationships": d["relationships"],
        "news": d["news"]["types"],
        "principles": d["news"]["principles"],
        "sessions": [s for s in d["intraday"]["sessions_uk"] if s["id"] in ("asia", "london", "us_data")],
        "slots": d["intraday"]["release_slots"],
        "strategies": d["strategies"]["items"],
        "correlations": correlations,
    }
    blob = json.dumps(data, ensure_ascii=False, default=str).replace("</", "<\\/")
    html = Path(template).read_text(encoding="utf-8").replace("__VERSION__", d["version"]).replace("__DATA__", blob)
    Path(out).parent.mkdir(exist_ok=True)
    Path(out).write_text(html, encoding="utf-8")
    print(f"Wrote {out} ({len(html) / 1024:.0f} KB)")
    return out


def positions(nodes, links):
    """Where to draw each circle: linked things close together, layers in their own areas."""
    centre = {"price": (0, 0), "drivers": (0, 0), "mining": (-1.0, .45), "markets": (.95, .55), "news": (-.5, -.85),
              "clock": (.35, -1.05), "strategies": (.95, -.6)}
    rng = np.random.default_rng(7)
    g = nx.Graph((e["from"], e["to"]) for e in links)
    ids = [n["id"] for n in nodes]
    g.add_nodes_from(ids)
    home = np.array([centre[n["layer"]] for n in nodes], float)
    start = home + rng.normal(0, .35, home.shape)
    spring = nx.spring_layout(g, pos=dict(zip(ids, start)), k=.34, iterations=60, seed=7)
    p = np.array([spring[i] for i in ids])
    p = (p - p.mean(0)) / p.std(0) * .45 + home * .85
    p *= (620, 520)
    pinned = ids.index("gold_price")
    driver = [i for i, n in enumerate(nodes) if n["layer"] == "drivers"]
    for _ in range(400):                       # push apart circles that are too close
        gap = p[:, None] - p[None]
        dist = np.hypot(gap[..., 0], gap[..., 1]) + np.eye(len(p)) * 1e9
        dist[dist == 0] = 1e-6
        room = np.full(dist.shape, 58.0)
        room[np.ix_(driver, driver)] = 92      # the busiest area, so give it more space
        room[pinned], room[:, pinned] = 105, 105
        p += (gap / dist[..., None] * (np.maximum(room - dist, 0) * .25)[..., None]).sum(1)
    return {i: (round(float(x)), round(float(y))) for i, (x, y) in zip(ids, p)}


def build_graph(yaml_path=HERE / "gold_ontology.yaml", template=HERE / "graph_template.html", out=ROOT / "docs" / "graph.html"):
    d = yaml.safe_load(Path(yaml_path).read_text(encoding="utf-8"))
    nodes, links = nodes_and_links(d)
    linked = {end for e in links for end in (e["from"], e["to"])}
    nodes = [n for n in nodes if n["id"] in linked]
    at = positions(nodes, links)
    for n in nodes:
        n["x"], n["y"] = at[n["id"]]
    scores = {r["id"]: r for r in rank(d)}
    for n in nodes:                            # strategies and the market clock have no score
        if n["id"] in scores:
            r = scores[n["id"]]
            n["pagerank"], n["pagerankPlace"] = round(r["pagerank"], 5), r["pagerank_place"]
            n["marketLinks"] = r["links"]
            n["bridge"], n["bridgePlace"] = round(r["betweenness"], 5), r["betweenness_place"]
    data = {"nodes": nodes, "links": links, "layers": LAYERS, "sources": d["sources"],
            "direction": d["schema"]["influence_direction"], "meaning": d["schema"]["link_meaning"]}
    blob = json.dumps(data, ensure_ascii=False, default=str).replace("</", "<\\/")
    html = Path(template).read_text(encoding="utf-8").replace("__DATA__", blob)
    Path(out).write_text(html, encoding="utf-8")
    print(f"Wrote {out} ({len(nodes)} things, {len(links)} links)")
    return out


if __name__ == "__main__":
    build()
    build_graph()
