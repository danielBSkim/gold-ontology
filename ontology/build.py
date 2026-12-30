"""Rebuilds everything after an edit to gold_ontology.yaml.

    py ontology/build.py

It checks the ontology first and stops if there is a mistake, then saves the standard
knowledge graph file, answers the standard questions, ranks the parts and rebuilds both
web pages.
"""

import sys

import ask
import build_rdf
import check_ontology
import make_explorer
import rank_parts

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if check_ontology.main():
        sys.exit("Fix the problems above, then run this again.")
    if build_rdf.main():
        sys.exit(1)
    sys.argv = sys.argv[:1]
    ask.main()
    rank_parts.main()
    make_explorer.build()
    make_explorer.build_graph()
