"""Checks the ontology for mistakes, so an edit cannot quietly break it.

Run it with:  py ontology/check_ontology.py
"""

import csv
import sys
from collections import Counter

import networkx as nx

from graph import ROOT, influence_graph, load, nodes_and_links

LINK_TESTS = ROOT / "results" / "ontology" / "link_tests.csv"
MORE_DRIVERS = ROOT / "results" / "ontology" / "more_drivers.csv"


def find_problems(d):
    nodes, links = nodes_and_links(d)
    schema = d["schema"]
    problems = []
    ids = Counter(n["id"] for n in nodes)
    problems += [f"'{i}' is used as an id {n} times" for i, n in ids.items() if n > 1]

    statuses, meanings = schema["evidence_status"], schema["link_meaning"]
    placed = [t for group in schema["influence_direction"].values() for t in group]
    problems += [f"Link type '{t}' needs exactly one influence direction" for t in meanings if placed.count(t) != 1]
    for e in links:
        name = f"{e['from']} -> {e['to']}"
        problems += [f"{name}: nothing in the ontology is called '{end}'" for end in (e["from"], e["to"]) if end not in ids]
        if e["type"] not in meanings:
            problems.append(f"{name}: unknown link type '{e['type']}'")
        if e["status"] not in statuses:
            problems.append(f"{name}: unknown evidence label '{e['status']}'")
        if e["type"] == "influences" and e["sign"] not in ("+", "-"):
            problems.append(f"{name}: needs a + or - sign")
    repeats = Counter((e["from"], e["to"], e["type"]) for e in links)
    problems += [f"{a} -> {b} ({t}) is listed {n} times" for (a, b, t), n in repeats.items() if n > 1]

    for key in ("knowledge", "markets"):
        for n in d[key]["nodes"]:
            if n["class"] not in d[key]["classes"]:
                problems.append(f"{n['id']}: unknown class '{n['class']}'")
            if n.get("source") and n["source"] not in d["sources"]:
                problems.append(f"{n['id']}: unknown source '{n['source']}'")

    linked = {end for e in links for end in (e["from"], e["to"])}
    quiet = {"lbma_auction_am", "lbma_auction_pm", "rollover"}      # times of day, listed for reference
    problems += [f"'{i}' is not linked to anything" for i in ids if i not in linked | quiet]

    g = influence_graph(d)
    for n in d["drivers"]:
        if n["id"] in g and not nx.has_path(g, n["id"], "gold_price"):
            problems.append(f"Driver '{n['id']}' has no route to the gold price")

    # A label must agree with the measured numbers
    if LINK_TESTS.exists():
        measured = {(r["from"], r["to"]): float(r["corr_2010_on"]) for r in csv.DictReader(LINK_TESTS.open(encoding="utf-8"))}
        if MORE_DRIVERS.exists():
            rows = csv.DictReader(MORE_DRIVERS.open(encoding="utf-8"))
            measured |= {(r["from"], r["to"]): float(r["corr_2010_on"]) for r in rows if r["compared_with"] == "same week"}
        for e in links:
            c = measured.get((e["from"], e["to"]))
            if c is None or e["type"] != "influences":
                continue
            name = f"{e['from']} -> {e['to']}"
            if e["corr"] is not None and abs(e["corr"] - c) > 0.011:
                problems.append(f"{name}: the ontology says {e['corr']:+.2f} but the data says {c:+.2f}")
            if e["status"] == "measured" and (abs(c) < 0.10 or (c > 0) != (e["sign"] == "+")):
                problems.append(f"{name}: labelled measured, but the data says {c:+.2f}")
    return problems


def main():
    d = load()
    nodes, links = nodes_and_links(d)
    problems = find_problems(d)
    print(f"{len(nodes)} things and {len(links)} links checked.")
    for p in problems:
        print("  PROBLEM:", p)
    print("No problems found." if not problems else f"{len(problems)} problems found.")
    return len(problems)


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
