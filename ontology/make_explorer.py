"""Builds the interactive ontology map (docs/index.html) from gold_ontology.yaml.

Run after editing the ontology:
    py ontology/make_explorer.py
It reads ontology/gold_ontology.yaml and results/ontology/driver_correlations.csv and
writes docs/index.html, the page GitHub Pages serves. Open it in a browser to check it.
"""

import csv
import json
from pathlib import Path

import yaml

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
    Path(out).parent.mkdir(exist_ok=True)
    Path(out).write_text(html, encoding="utf-8")
    print(f"Wrote {out} ({len(html) / 1024:.0f} KB)")
    return out


if __name__ == "__main__":
    build()
