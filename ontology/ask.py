"""Ask the ontology questions.

    py ontology/ask.py                      answers the standard questions below
    py ontology/ask.py trace natural_gas    shows every step from one thing to the gold price

The standard questions are written in SPARQL, the query language for knowledge graphs.
"""

import sys

import networkx as nx
from rdflib import Graph

from build_rdf import OUT
from graph import ROOT, influence_graph, load

ANSWERS = ROOT / "results" / "ontology" / "questions.md"
PREFIX = """PREFIX go: <https://danielbskim.github.io/gold-ontology/schema#>
PREFIX id: <https://danielbskim.github.io/gold-ontology/id/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""

QUESTIONS = [
    ("Which links between drivers and gold have held up in the data?", ["From", "To", "Weekly correlation"], """
SELECT ?a ?b ?c WHERE { ?l go:kind go:influences ; go:evidence "measured" ; go:source/rdfs:label ?a ;
  go:target/rdfs:label ?b ; go:weeklyCorrelation ?c } ORDER BY DESC(ABS(?c))"""),
    ("Which drivers are said to move gold directly but have never been tested?", ["Driver"], """
SELECT ?a WHERE { ?l go:kind go:influences ; go:evidence "untested" ; go:source/rdfs:label ?a ;
  go:target id:gold_price } ORDER BY ?a"""),
    ("Which news reaches gold through a link that held up in the data?", ["News", "Through"], """
SELECT ?n ?d WHERE { ?news a go:NewsType ; rdfs:label ?n ; go:affects ?drv . ?drv rdfs:label ?d .
  ?l go:kind go:influences ; go:source ?drv ; go:target id:gold_price ; go:evidence "measured" } ORDER BY ?n ?d"""),
    ("Which drivers have the most strategies been built on, and how many of those were rejected?",
     ["Driver", "Strategies", "Rejected"], """
SELECT ?d (COUNT(?s) AS ?n) (SUM(IF(?v = "rejected", 1, 0)) AS ?r) WHERE { ?s a go:Strategy ; go:verdict ?v ;
  go:builtOn ?drv . ?drv a go:Driver ; rdfs:label ?d } GROUP BY ?d ORDER BY DESC(?n) ?d"""),
    ("Which driver links held up, but have only been used by strategies that were rejected?", ["Driver"], """
SELECT DISTINCT ?d WHERE { ?l go:kind go:influences ; go:evidence "measured" ; go:source ?drv . ?drv rdfs:label ?d .
  FILTER EXISTS { ?s go:builtOn ?drv }
  FILTER NOT EXISTS { ?s2 go:builtOn ?drv ; go:verdict ?v . FILTER(?v != "rejected") } } ORDER BY ?d"""),
    ("Who trades each gold product?", ["Product", "Traded by"], """
SELECT ?p (GROUP_CONCAT(?w; separator=", ") AS ?who) WHERE { { SELECT ?p ?w WHERE { ?x go:trades ?i .
  ?x rdfs:label ?w . ?i rdfs:label ?p } ORDER BY ?p ?w } } GROUP BY ?p ORDER BY ?p"""),
    ("What does mining need that is made from natural gas or steel, at any number of steps?", ["Item", "Made from"], """
SELECT ?i ?m WHERE { ?x go:madeFrom+ ?mat . ?x rdfs:label ?i . ?mat rdfs:label ?m .
  FILTER(?mat IN (id:natural_gas, id:steel)) } ORDER BY ?m ?i"""),
]


def trace(d, start, end="gold_price"):
    """The shortest route from one thing to another, following cause and effect."""
    g = influence_graph(d)
    if start not in g:
        close = [n for n in g if start.lower() in n or start.lower() in g.nodes[n]["label"].lower()]
        raise SystemExit(f"Nothing is called '{start}'." + (f" Did you mean: {', '.join(close)}?" if close else ""))
    if not nx.has_path(g, start, end):
        return None
    path = nx.shortest_path(g, start, end)
    return [(g.nodes[a]["label"], g.nodes[b]["label"], min(g[a][b].values(), key=lambda e: e["link"]["status"] == "described")["link"])
            for a, b in zip(path, path[1:])]


def trace_text(d, start):
    steps = trace(d, start)
    if steps is None:
        return "No route to the gold price."
    if not steps:
        return "That is the gold price."
    return " → ".join([steps[0][0]] + [f"{b} ({link['status']})" for _, b, link in steps])


def main():
    d = load()
    if len(sys.argv) > 2 and sys.argv[1] == "trace":
        print(trace_text(d, sys.argv[2]))
        return
    if not OUT.exists():
        raise SystemExit("Run this first:  py ontology/build_rdf.py")
    g = Graph().parse(OUT)
    out = ["# Questions the ontology can answer", "",
           "Made by `ontology/ask.py` from `ontology/gold_ontology.ttl`. The query for each one is in that script.", ""]
    for question, columns, query in QUESTIONS:
        rows = [[str(v) for v in row] for row in g.query(PREFIX + query)]
        out += [f"## {question}", ""]
        out += ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
        out += ["| " + " | ".join(r) + " |" for r in rows] + [""]
    out += ["## How does a shock reach the gold price?", "",
            "The shortest route from each starting point. The label after each step is its evidence: "
            "\"described\" means how the industry works, not a tested price effect.", ""]
    out += [f"- {trace_text(d, s)}" for s in ("natural_gas", "extreme_weather", "geopolitical_shock", "fomc_decision",
                                              "etf_investors", "india_budget")]
    ANSWERS.parent.mkdir(parents=True, exist_ok=True)
    ANSWERS.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(out))
    print(f"\nSaved to {ANSWERS.relative_to(ROOT)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
