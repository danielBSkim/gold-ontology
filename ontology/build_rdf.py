"""Saves the ontology in RDF, the standard format for knowledge graphs, and checks it.

RDF stores facts as "subject, relationship, object", so tools such as Protege and
GraphDB can open the file and it can be searched with the SPARQL query language.

Run it with:  py ontology/build_rdf.py
It writes ontology/gold_ontology.ttl and checks it against the rules in shapes.ttl.
"""

import sys

from pyshacl import validate
from rdflib import OWL, RDF, RDFS, XSD, Graph, Literal, Namespace, URIRef

from graph import HERE, LAYERS, load, nodes_and_links

BASE = "https://danielbskim.github.io/gold-ontology/"
GO = Namespace(BASE + "schema#")        # classes and relationships
ID = Namespace(BASE + "id/")            # the things themselves
OUT = HERE / "gold_ontology.ttl"
SHAPES = HERE / "shapes.ttl"


def camel(name):
    first, *rest = name.split("_")
    return first + "".join(w.capitalize() for w in rest)


def build(d):
    nodes, links = nodes_and_links(d)
    g = Graph()
    g.bind("go", GO); g.bind("id", ID); g.bind("owl", OWL)
    onto = URIRef(BASE + "schema")
    g.add((onto, RDF.type, OWL.Ontology))
    g.add((onto, RDFS.label, Literal("Gold market ontology", lang="en")))
    g.add((onto, OWL.versionInfo, Literal(d["version"])))

    # classes
    meanings = {**d["schema"]["classes"], **d["knowledge"]["classes"], **d["markets"]["classes"],
                "Session": "A trading session or fixed time of day", "ReleaseSlot": "A fixed time when US data come out"}
    g.add((GO.Thing, RDF.type, OWL.Class)); g.add((GO.Thing, RDFS.label, Literal("Part of the gold market", lang="en")))
    for c in sorted({n["class"] for n in nodes}):
        g.add((GO[c], RDF.type, OWL.Class))
        g.add((GO[c], RDFS.subClassOf, GO.Thing))
        g.add((GO[c], RDFS.label, Literal(c, lang="en")))
        g.add((GO[c], RDFS.comment, Literal(meanings[c], lang="en")))

    # relationships
    for t in sorted({e["type"] for e in links}):
        g.add((GO[camel(t)], RDF.type, OWL.ObjectProperty))
        g.add((GO[camel(t)], RDFS.label, Literal(d["schema"]["link_meaning"][t], lang="en")))
    for p in ("layer", "sign", "evidence", "weeklyCorrelation", "jointEffect", "verdict", "result"):
        g.add((GO[p], RDF.type, OWL.DatatypeProperty))
    # A Link repeats a relationship as a thing of its own, so that it can carry evidence
    g.add((GO.Link, RDF.type, OWL.Class))
    g.add((GO.Link, RDFS.comment, Literal("One relationship, with its sign and evidence", lang="en")))
    for p in ("source", "target", "kind"):
        g.add((GO[p], RDF.type, OWL.ObjectProperty))

    for n in nodes:
        s = ID[n["id"]]
        g.add((s, RDF.type, GO[n["class"]]))
        g.add((s, RDFS.label, Literal(n["label"], lang="en")))
        g.add((s, GO.layer, Literal(LAYERS[n["layer"]])))
        if n["description"]:
            g.add((s, RDFS.comment, Literal(n["description"], lang="en")))
        if n.get("source"):
            g.add((s, RDFS.seeAlso, URIRef(d["sources"][n["source"]]["url"])))
        for key in ("verdict", "result"):
            if n.get(key):
                g.add((s, GO[key], Literal(n[key])))
    for e in links:
        a, b, p = ID[e["from"]], ID[e["to"]], GO[camel(e["type"])]
        g.add((a, p, b))
        s = ID[f"link/{e['from']}-{e['type']}-{e['to']}"]
        g.add((s, RDF.type, GO.Link)); g.add((s, GO.source, a)); g.add((s, GO.target, b)); g.add((s, GO.kind, p))
        g.add((s, GO.evidence, Literal(e["status"])))
        if e["sign"]:
            g.add((s, GO.sign, Literal(e["sign"])))
        if e["corr"] is not None:
            g.add((s, GO.weeklyCorrelation, Literal(e["corr"], datatype=XSD.decimal)))
        if e["joint"] is not None:
            g.add((s, GO.jointEffect, Literal(e["joint"], datatype=XSD.decimal)))
        if e["note"]:
            g.add((s, RDFS.comment, Literal(e["note"], lang="en")))
    return g


def main():
    g = build(load())
    ok, _, report = validate(g, shacl_graph=str(SHAPES), inference="rdfs")
    if not ok:
        print(report)
        return 1
    OUT.write_text(g.serialize(format="turtle"), encoding="utf-8", newline="\n")
    print(f"Wrote {OUT.name}: {len(g)} facts. All of them follow the rules in {SHAPES.name}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
