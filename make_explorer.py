"""Builds ontology_explorer.html (the interactive ontology map) from gold_ontology.yaml.

Run after editing the ontology:
    py make_explorer.py
It reads gold_ontology.yaml and results/driver_correlations.csv and writes
ontology_explorer.html next to them, plus docs/index.html (the copy GitHub Pages
serves). Open either file in a browser.
"""

import csv
import json
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent


def build(yaml_path=HERE / "gold_ontology.yaml", corr_path=HERE / "results" / "driver_correlations.csv",
          template=HERE / "explorer_template.html", out=HERE / "ontology_explorer.html"):
    d = yaml.safe_load(Path(yaml_path).read_text(encoding="utf-8"))
    correlations = []
    if Path(corr_path).exists():
        for r in csv.DictReader(open(corr_path, encoding="utf-8")):
            correlations.append({"driver": r["driver"], "expected": r["expected"], "corr": float(r["corr_full"]),
                                 "before2022": float(r["corr_2010_2021"]), "since2022": float(r["corr_2022_on"]),
                                 "verdict": r["verdict_full"]})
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
    html = Path(template).read_text(encoding="utf-8").replace("__DATA__", blob)
    Path(out).write_text(html, encoding="utf-8")
    docs = HERE / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "index.html").write_text(html, encoding="utf-8")
    print(f"Wrote {out} and docs/index.html ({len(html) / 1024:.0f} KB)")
    return out


if __name__ == "__main__":
    build()
