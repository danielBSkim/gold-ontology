# Ontology

The model of what moves the gold price.

| File | What it is |
|---|---|
| `gold_ontology.yaml` | The ontology, version 0.5: drivers, relationships with evidence labels, news types, market clock, strategies, execution costs |
| `gold_ontology_v0.3.yaml` | The previous version, kept for comparison |
| `measure_drivers.py` | Downloads weekly data for each driver (FRED, Yahoo Finance) and measures its correlation with gold. Output: `results/ontology/` |
| `make_explorer.py` + `explorer_template.html` | Build the interactive map in `docs/index.html` from the YAML |
| `draw_graph.py` | Draws the earlier network graphs (`gold_ontology.html`, `knowledge_graph.html`) |

After editing the YAML, run `py ontology/make_explorer.py` to update the map.
