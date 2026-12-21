"""Draw the gold ontology as interactive graphs.

Signal layer (default): the drivers of the gold price. If
results/ontology/driver_correlations.csv exists (made by measure_drivers.py), arrows
into gold use the MEASURED strength from real data; arrows with no data keep
the guessed strength from the YAML and are drawn dotted.
Saves gold_ontology.html.

Knowledge layer: the mining supply chain, from companies down to the
materials their equipment is made of. Saves knowledge_graph.html.

Run it with:  py ontology/draw_graph.py               (signal layer)
              py ontology/draw_graph.py knowledge     (knowledge layer)
              py ontology/draw_graph.py all           (both)
"""

import csv
import sys
import webbrowser
from pathlib import Path

import networkx as nx
import yaml
from pyvis.network import Network

HERE = Path(__file__).resolve().parent   # ontology/
ONTOLOGY_FILE = HERE / "gold_ontology.yaml"
RESULTS_FILE = HERE.parent / "results" / "ontology" / "driver_correlations.csv"
OUTPUT_FILE = HERE / "gold_ontology.html"
KNOWLEDGE_OUTPUT_FILE = HERE / "knowledge_graph.html"

CATEGORY_COLOURS = {
    "macro": "#378ADD",
    "demand": "#1D9E75",
    "risk": "#D85A30",
    "market": "#D4537E",
    "environment": "#7F77DD",
}

# Knowledge layer: one colour per class, in a fixed order
CLASS_COLOURS = {
    "Asset": "#EF9F27",
    "Output": "#BA7517",
    "MiningCompany": "#185FA5",
    "CompanyFactor": "#378ADD",
    "MineType": "#0F6E56",
    "Process": "#1D9E75",
    "Equipment": "#5E5E5E",
    "Input": "#D85A30",
    "Material": "#993C1D",
    "Risk": "#A32D2D",
    "SignalNode": "#7F77DD",
}
ASSET_COLOUR = "#EF9F27"
POSITIVE_EDGE = "#3B6D11"    # up pushes the target up
NEGATIVE_EDGE = "#A32D2D"    # up pushes the target down
WEAK_EDGE = "#B3B3B3"        # measured, but no real link in the data
WEAK = 0.10


# ---------------------------------------------------------------- loading
def load_ontology():
    with open(ONTOLOGY_FILE, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_measurements():
    """Measured correlations keyed by driver label, or {} if not run yet."""
    if not RESULTS_FILE.exists():
        return {}
    with open(RESULTS_FILE, encoding="utf-8") as f:
        return {row["driver"]: row for row in csv.DictReader(f)}


def build_graph(onto, measured):
    g = nx.DiGraph()
    asset = onto["asset"]
    g.add_node(asset["id"], label=asset["label"], kind="asset",
               indicator=asset["indicator"])
    for d in onto["drivers"]:
        g.add_node(d["id"], label=d["label"], kind="driver",
                   category=d["category"], mechanism=d["mechanism"],
                   indicator=d["indicator"], measured=measured.get(d["label"]))

    for r in onto["relationships"]:
        for end in (r["from"], r["to"]):
            if end not in g:
                raise ValueError(f"Relationship uses unknown node '{end}'")
        m = g.nodes[r["from"]].get("measured") if r["to"] == "gold_price" else None
        g.add_edge(r["from"], r["to"], sign=r["sign"], note=r.get("note", ""),
                   guess=r.get("strength", 0.5),
                   measured=m,
                   strength=abs(float(m["corr_full"])) if m else r.get("strength", 0.5))
    return g


# ---------------------------------------------------------------- tooltips
def measured_lines(m):
    return [
        f"Measured correlation with gold: {float(m['corr_full']):+.2f} (2010-now)",
        f"  2010-2021: {float(m['corr_2010_2021']):+.2f}   2022-now: {float(m['corr_2022_on']):+.2f}",
        f"  Verdict: {m['verdict_full']} (since 2022: {m['verdict_2022_on']})",
    ]


def node_tooltip(data):
    ind = data["indicator"]
    lines = [data["label"]]
    if data.get("mechanism"):
        lines.append(data["mechanism"])
    lines.append(f"Measured by: {ind['name']} ({ind['source']}: {ind['code']})")
    if data.get("measured"):
        lines += [""] + measured_lines(data["measured"])
    elif data["kind"] == "driver":
        lines.append("No free data series yet: strength is a guess.")
    return "\n".join(lines)


def edge_tooltip(g, src, dst, data):
    positive = data["sign"] == "+"
    lines = [f"{g.nodes[src]['label']} {'raises' if positive else 'lowers'} "
             f"{g.nodes[dst]['label']} (expected)"]
    if data["measured"]:
        lines += measured_lines(data["measured"])
        lines.append(f"  (my original guess was {data['guess']})")
    else:
        lines.append(f"Strength {data['strength']}: a guess, not yet measured")
    if data["note"]:
        lines.append(data["note"])
    return "\n".join(lines)


# ---------------------------------------------------------------- drawing
def edge_style(data):
    """Colour, width, dashes and label for one arrow."""
    m = data["measured"]
    if m:
        corr = float(m["corr_full"])
        if abs(corr) < WEAK:
            return WEAK_EDGE, 1.5, [6, 6], f"{corr:+.2f}"
        colour = POSITIVE_EDGE if corr > 0 else NEGATIVE_EDGE
        return colour, 2 + 14 * abs(corr), False, f"{corr:+.2f}"
    colour = POSITIVE_EDGE if data["sign"] == "+" else NEGATIVE_EDGE
    return colour, 1 + 4 * data["strength"], [2, 6], data["sign"]


LEGEND = """
<div style="position:absolute;bottom:12px;left:12px;z-index:10;background:#fff;
     border:1px solid #ddd;border-radius:8px;padding:10px 14px;font:13px sans-serif;
     color:#2C2C2C;line-height:1.7">
  <b>Gold price ontology</b><br>
  <span style="color:#3B6D11">&#9644;</span> raises gold &nbsp;
  <span style="color:#A32D2D">&#9644;</span> lowers gold<br>
  Solid, labelled with a number: measured from data (thicker = stronger)<br>
  Grey dashed: measured, no real link (|r| &lt; 0.10)<br>
  Dotted, labelled + or &minus;: not measured yet (a guess)<br>
  Node colours: <span style="color:#378ADD">macro</span> &middot;
  <span style="color:#1D9E75">demand</span> &middot;
  <span style="color:#D85A30">risk</span> &middot;
  <span style="color:#D4537E">market</span> &middot;
  <span style="color:#7F77DD">environment</span><br>
  Hover over anything for details.
</div>
"""


def draw(g):
    net = Network(height="800px", width="100%", directed=True,
                  bgcolor="#ffffff", font_color="#2C2C2C",
                  cdn_resources="remote")
    net.barnes_hut(gravity=-4000, central_gravity=0.4, spring_length=120)

    for node_id, data in g.nodes(data=True):
        if data["kind"] == "asset":
            colour, size = ASSET_COLOUR, 40
        else:
            colour, size = CATEGORY_COLOURS[data["category"]], 22
        net.add_node(node_id, label=data["label"], title=node_tooltip(data),
                     color=colour, size=size, shape="dot",
                     font={"size": 18})

    for src, dst, data in g.edges(data=True):
        colour, width, dashes, label = edge_style(data)
        net.add_edge(src, dst, title=edge_tooltip(g, src, dst, data),
                     color=colour, width=width, dashes=dashes, label=label,
                     font={"size": 16, "background": "#ffffff", "strokeWidth": 0})

    html = net.generate_html()
    html = html.replace("<body>", "<body>" + LEGEND, 1)
    OUTPUT_FILE.write_text(html, encoding="utf-8")


def print_summary(g, measured):
    print(f"Ontology loaded: {g.number_of_nodes()} concepts, {g.number_of_edges()} relationships")
    print("Using measured strengths from results/ontology/driver_correlations.csv" if measured
          else "No results yet (run measure_drivers.py): all strengths are guesses")
    direct = sorted(g.predecessors("gold_price"),
                    key=lambda n: -g.edges[n, "gold_price"]["strength"])
    measured_direct = [n for n in direct if g.edges[n, "gold_price"]["measured"]]
    guessed_direct = [n for n in direct if not g.edges[n, "gold_price"]["measured"]]
    if measured_direct:
        print("\nMeasured direct drivers, strongest first (correlation, 2010-now):")
        for n in measured_direct:
            corr = float(g.edges[n, "gold_price"]["measured"]["corr_full"])
            print(f"  {corr:+.2f}  {g.nodes[n]['label']}")
    print("\nNot measured yet (guessed strength, not comparable with the numbers above):")
    for n in guessed_direct:
        e = g.edges[n, "gold_price"]
        print(f"  {e['sign']}  {g.nodes[n]['label']:<28} guess {e['guess']}")
    indirect = [n for n in nx.ancestors(g, "gold_price") if n not in direct]
    if indirect:
        print("\nIndirect drivers (act through other drivers):")
        for n in indirect:
            path = nx.shortest_path(g, n, "gold_price")
            print("  " + " -> ".join(g.nodes[p]["label"] for p in path))


# ---------------------------------------------------------------- knowledge layer
# Columns of the layered layout, left to right: outputs on the left, raw
# materials on the right, so the supply chain reads from product to source.
CLASS_LEVEL = {
    "Asset": 0, "Output": 0,
    "MiningCompany": 1, "CompanyFactor": 1, "Risk": 1, "SignalNode": 1,
    "MineType": 2, "Process": 2,
    "Equipment": 3,
    "Input": 4,
    "Material": 5,
}


def build_knowledge_graph(onto):
    """The mining knowledge graph, plus any signal-layer nodes it links to."""
    k = onto["knowledge"]
    signal_labels = {onto["asset"]["id"]: onto["asset"]["label"]}
    signal_labels.update({d["id"]: d["label"] for d in onto["drivers"]})

    g = nx.DiGraph()
    for n in k["nodes"]:
        g.add_node(n["id"], label=n["label"], cls=n["class"],
                   description=n.get("description", ""))
    for r in k["relationships"]:
        for end in (r["from"], r["to"]):
            if end in g:
                continue
            if end not in signal_labels:
                raise ValueError(f"Knowledge relationship uses unknown node '{end}'")
            g.add_node(end, label=signal_labels[end], cls="SignalNode",
                       description="Also part of the signal layer (gold price drivers).")
        g.add_edge(r["from"], r["to"], type=r["type"], note=r.get("note", ""))
    return g


KNOWLEDGE_LEGEND_ROWS = "".join(
    f'<span style="color:{c}">&#9679;</span> {name}<br>'
    for name, c in [("Asset / output", "#EF9F27"), ("Mining company", "#185FA5"),
                    ("Company factor", "#378ADD"), ("Mine type", "#0F6E56"),
                    ("Process", "#1D9E75"), ("Equipment", "#5E5E5E"),
                    ("Input", "#D85A30"), ("Material", "#993C1D"),
                    ("Risk", "#A32D2D"), ("Signal-layer driver", "#7F77DD")])

KNOWLEDGE_LEGEND = f"""
<div style="position:absolute;bottom:12px;right:12px;z-index:10;background:#fff;
     border:1px solid #ddd;border-radius:8px;padding:10px 14px;font:13px sans-serif;
     color:#2C2C2C;line-height:1.6">
  <b>Gold mining knowledge layer</b><br>
  Left: what is produced. Right: raw materials.<br>
  {KNOWLEDGE_LEGEND_ROWS}
  Arrow labels show the relationship. Hover for details.
</div>
"""


def draw_knowledge(g, onto):
    rel_types = onto["knowledge"].get("relationship_types", {})
    net = Network(height="900px", width="100%", directed=True,
                  bgcolor="#ffffff", font_color="#2C2C2C",
                  cdn_resources="remote")
    for node_id, d in g.nodes(data=True):
        net.add_node(node_id, label=d["label"],
                     title=f"{d['label']} ({d['cls']})\n{d['description']}",
                     color=CLASS_COLOURS[d["cls"]], shape="box",
                     level=CLASS_LEVEL[d["cls"]],
                     font={"size": 16, "color": "#ffffff"}, margin=8)
    for src, dst, d in g.edges(data=True):
        tip = f"{g.nodes[src]['label']} {rel_types.get(d['type'], d['type'])} {g.nodes[dst]['label']}"
        if d["note"]:
            tip += f"\n{d['note']}"
        net.add_edge(src, dst, label=d["type"], title=tip, color="#B3B3B3", width=1,
                     font={"size": 11, "color": "#5E5E5E", "background": "#ffffff",
                           "strokeWidth": 0})
    net.set_options("""{
      "layout": {"hierarchical": {"enabled": true, "direction": "LR",
                 "levelSeparation": 300, "nodeSpacing": 48,
                 "sortMethod": "directed", "shakeTowards": "roots"}},
      "physics": {"enabled": false},
      "edges": {"smooth": {"type": "cubicBezier", "forceDirection": "horizontal"}},
      "interaction": {"hover": true}
    }""")
    html = net.generate_html()
    html = html.replace("<body>", "<body>" + KNOWLEDGE_LEGEND, 1)
    KNOWLEDGE_OUTPUT_FILE.write_text(html, encoding="utf-8")


def print_knowledge_summary(g):
    counts = {}
    for _, d in g.nodes(data=True):
        counts[d["cls"]] = counts.get(d["cls"], 0) + 1
    print(f"Knowledge layer: {g.number_of_nodes()} concepts, {g.number_of_edges()} relationships")
    print("  " + ", ".join(f"{c}: {n}" for c, n in counts.items()))
    # Example of what the graph can answer: what does a rise in natural gas touch?
    if "natural_gas" in g:
        reach = nx.ancestors(g, "natural_gas")
        print("\nExample query - what relies on natural gas, directly or through the chain:")
        print("  " + ", ".join(sorted(g.nodes[n]["label"] for n in reach)))


# ---------------------------------------------------------------- main
if __name__ == "__main__":
    layer = sys.argv[1].lower() if len(sys.argv) > 1 else "signal"
    if layer not in ("signal", "knowledge", "all"):
        raise SystemExit("Usage: py ontology/draw_graph.py [signal | knowledge | all]")
    onto = load_ontology()

    if layer in ("signal", "all"):
        measured = load_measurements()
        graph = build_graph(onto, measured)
        print_summary(graph, measured)
        draw(graph)
        print(f"\nSignal graph saved to {OUTPUT_FILE}")
        webbrowser.open(OUTPUT_FILE.as_uri())

    if layer in ("knowledge", "all"):
        if layer == "all":
            print("\n" + "-" * 60)
        kg = build_knowledge_graph(onto)
        print_knowledge_summary(kg)
        draw_knowledge(kg, onto)
        print(f"\nKnowledge graph saved to {KNOWLEDGE_OUTPUT_FILE}")
        webbrowser.open(KNOWLEDGE_OUTPUT_FILE.as_uri())
