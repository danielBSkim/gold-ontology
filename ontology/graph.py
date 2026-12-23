"""Turns gold_ontology.yaml into one connected graph, used by every other script here.

The YAML is written in layers because that is easy to read and edit. This file joins the
layers into a single list of things (nodes) and a single list of links between them.
"""

from pathlib import Path

import networkx as nx
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ONTOLOGY_FILE = HERE / "gold_ontology.yaml"

LAYERS = {
    "price": "Gold price",
    "drivers": "Drivers",
    "news": "News",
    "markets": "Markets and trading",
    "mining": "Mining and supply",
    "clock": "Market clock",
    "strategies": "Strategies",
}


def load(path=ONTOLOGY_FILE):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def nodes_and_links(d):
    """Every thing and every link in the ontology, as two plain lists."""
    nodes, links = [], []

    def node(item, layer, cls, description, **extra):
        nodes.append({"id": item["id"], "label": item["label"], "layer": layer, "class": cls,
                      "description": description or "", **{k: v for k, v in extra.items() if v}})

    def link(a, b, kind, status, layer, sign=None, evidence=None, note=None):
        evidence = evidence or {}
        links.append({"from": a, "to": b, "type": kind, "status": status, "layer": layer, "sign": sign,
                      "corr": evidence.get("weekly_corr"), "joint": evidence.get("joint_effect"),
                      "note": ". ".join(str(t).rstrip(".") for t in (note, evidence.get("note")) if t)})

    # drivers and the gold price
    node(d["asset"], "price", "Asset", "The price of an ounce of gold in US dollars, the thing being explained.")
    for x in d["drivers"]:
        ind = x["indicator"]
        node(x, "drivers", "Driver", x["mechanism"], category=d["categories"].get(x["category"], x["category"]),
             measured_by=f"{ind['name']} ({ind['source']})")
    for r in d["relationships"]:
        link(r["from"], r["to"], r["type"], r["evidence"]["status"], "drivers", r["sign"], r["evidence"], r.get("note"))

    # news and the market clock
    for x in d["news"]["types"]:
        node(x, "news", "NewsType", x["gold_reaction"], when=x["when"])
        for a in x["affects"]:
            link(x["id"], a["to"], "affects", x["evidence"]["status"], "news", a["sign"])
        if x.get("timed_by"):
            link(x["id"], x["timed_by"], "timed_by", "described", "clock")
    for x in d["intraday"]["sessions_uk"]:
        node(x, "clock", "Session", x.get("note"), when=x["time"] + " UK")
    for x in d["intraday"]["release_slots"]:
        node({"id": x["id"], "label": f"US data at {x['time_uk']} UK"}, "clock", "ReleaseSlot",
             "Typical releases: " + ", ".join(x["examples"]), when=x["time_uk"] + " UK")

    # mining and markets share one layout
    for key, layer in (("knowledge", "mining"), ("markets", "markets")):
        for x in d[key]["nodes"]:
            node(x, layer, x["class"], x.get("description"), source=x.get("source"))
        for r in d[key]["relationships"]:
            link(r["from"], r["to"], r["type"], "described", layer, note=r.get("note"))

    # strategies
    for x in d["strategies"]["items"]:
        node(x, "strategies", "Strategy", x["idea"], result=x["headline"], lesson=x["lesson"], verdict=x["status"])
        for u in x["uses"]:
            link(x["id"], u, "built_on", "described", "strategies")
    for product, tested in d["markets"]["tested_on"].items():
        for s in tested:
            link(s, product, "tested_on", "described", "strategies")
    return nodes, links


def influence_graph(d):
    """A graph whose arrows follow cause and effect, for tracing a shock through the market."""
    nodes, links = nodes_and_links(d)
    direction = d["schema"]["influence_direction"]
    g = nx.MultiDiGraph()
    for n in nodes:
        g.add_node(n["id"], **n)
    for e in links:
        if e["type"] in direction["forward"]:
            g.add_edge(e["from"], e["to"], link=e)
        elif e["type"] in direction["reverse"]:
            g.add_edge(e["to"], e["from"], link=e)
    return g
