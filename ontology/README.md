# Ontology

The model of what moves the gold price and how gold is mined and traded.

| File | What it is |
|---|---|
| `gold_ontology.yaml` | The ontology itself, and the only file to edit by hand: drivers, relationships with evidence labels, news, mining, markets, market clock, strategies, execution costs and sources |
| `build.py` | Run after every edit. Checks the ontology, then rebuilds everything below |
| `check_ontology.py` | Finds mistakes: broken links, repeated names, or a label that disagrees with the measured numbers |
| `graph.py` | Joins the layers into one graph, used by the other scripts |
| `build_rdf.py`, `shapes.ttl` | Save the graph in RDF (`gold_ontology.ttl`) and check it against written rules |
| `ask.py` | Answers questions about the graph, and traces a shock to the gold price |
| `rank_parts.py` | Ranks the parts with PageRank (best connected) and betweenness (biggest bridges) |
| `make_explorer.py`, `explorer_template.html`, `graph_template.html` | Build the two web pages, `docs/index.html` and `docs/graph.html` |
| `measure_drivers.py` | Downloads weekly data for each driver (FRED, Yahoo Finance) and measures its correlation with gold |
| `measure_links.py` | Tests the links between drivers, and six drivers together |
| `measure_more_drivers.py` | Tests war risk, futures positioning, policy uncertainty and gold volatility, with rules fixed in advance |
| `gold_ontology_v0.3.yaml` | An early version, kept for comparison |
| `draw_graph.py` | Draws the earlier network graphs (`gold_ontology.html`, `knowledge_graph.html`) |

After editing the YAML, run `py ontology/build.py`.
