"""Run the TRL-5 evidence checks and write data/validation/trl5_report.json.

Pass means the integrated evidence policy places authored landmark and novel
protocols in the pre-specified band, real public data are on disk, and the
synthetic corpus meets its size contract. It does not mean clinical validation.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.engine import load_index, map_gene, score_protocol  # noqa: E402

GATES = {
    "landmark_band_accuracy_min": 0.80,
    "novel_band_accuracy_min": 0.75,
    "registry_trial_min": 25,
    "uniprot_min": 8,
    "resolved_landmark_pmid_min": 7,
    "synthetic_protocol_min": 100,
    "synthetic_study_min": 150,
    "real_source_min": 4,
}


def accuracy(rows: list[dict]) -> float:
    if not rows:
        return 0.0
    return sum(1 for row in rows if row["pass"]) / len(rows)


def main() -> None:
    index = load_index(ROOT / "data")
    cases = json.loads((ROOT / "data" / "evaluation" / "protocols.json").read_text(encoding="utf-8"))
    evaluated = []
    loo = []
    for case in cases:
        scored = score_protocol(case["protocol"], index)
        row = {
            "id": case["id"],
            "split": case["split"],
            "expected_band": case["expected_band"],
            "band": scored["band"],
            "feasibility": scored["feasibility"],
            "evidence_level": scored["evidence_level"],
            "retrieved": [item["id"] for item in scored["retrieved_trials"]],
            "pass": scored["band"] == case["expected_band"],
            "rationale": case["rationale"],
        }
        evaluated.append(row)
        if case.get("hide_trial_ids"):
            hidden = score_protocol(case["protocol"], index, hide_ids=case["hide_trial_ids"])
            loo.append(
                {
                    "id": case["id"],
                    "hidden": case["hide_trial_ids"],
                    "full_band": scored["band"],
                    "full_score": scored["feasibility"],
                    "loo_band": hidden["band"],
                    "loo_score": hidden["feasibility"],
                    "dropped": hidden["band"] != scored["band"] or hidden["feasibility"] != scored["feasibility"],
                }
            )
    splits = {}
    for name in ("landmark", "novel"):
        subset = [row for row in evaluated if row["split"] == name]
        splits[name] = {"n": len(subset), "accuracy": round(accuracy(subset), 3), "misses": [row["id"] for row in subset if not row["pass"]]}

    synthetic = json.loads((ROOT / "data" / "synthetic" / "manifest.json").read_text(encoding="utf-8"))
    protocols = json.loads((ROOT / "data" / "synthetic" / "protocols.json").read_text(encoding="utf-8"))
    required = {
        "title",
        "gene",
        "modality",
        "action",
        "population",
        "preclinical_model",
        "biomarker",
        "endpoint_class",
        "phase",
        "mechanism_summary",
        "orcid",
    }
    schema_failures = [
        row["protocol_id"]
        for row in protocols
        if any(not row["protocol"].get(key) and row["protocol"].get(key) != 0 for key in required)
    ]
    bands = Counter(score_protocol(row["protocol"], index)["band"] for row in protocols)
    manifest = json.loads((ROOT / "data" / "real" / "manifest.json").read_text(encoding="utf-8"))
    counts = manifest.get("counts", {})
    resolved_pmids = sum(1 for row in index.landmarks if str(row.get("pmid") or "").isdigit())
    source_files = [
        name
        for name in ("clinical_trials.json", "uniprot.json", "ncbi_gene.json", "opentargets.json", "reactome.json", "chembl.json", "europepmc.json")
        if (ROOT / "data" / "real" / name).exists() and (ROOT / "data" / "real" / name).stat().st_size > 20
    ]
    mapped = map_gene("IL1B", index)
    checks = {
        "landmark_accuracy": splits["landmark"]["accuracy"] >= GATES["landmark_band_accuracy_min"],
        "novel_accuracy": splits["novel"]["accuracy"] >= GATES["novel_band_accuracy_min"],
        "registry_trials": counts.get("clinical_trials", 0) >= GATES["registry_trial_min"],
        "uniprot": counts.get("uniprot", 0) >= GATES["uniprot_min"],
        "resolved_pmids": resolved_pmids >= GATES["resolved_landmark_pmid_min"],
        "synthetic_protocols": synthetic.get("protocols", 0) >= GATES["synthetic_protocol_min"],
        "synthetic_studies": synthetic.get("mechanistic_studies", 0) >= GATES["synthetic_study_min"],
        "real_sources": len(source_files) >= GATES["real_source_min"],
        "synthetic_schema": len(schema_failures) == 0,
        "mapper_il1b_has_cantos": any(row.get("id") == "CANTOS" for row in mapped.get("curated_trials") or []),
        "mapper_il1b_has_registry": len(mapped.get("registry_trials") or []) >= 1,
        "synthetic_score_not_constant": len(bands) >= 2,
    }
    report = {
        "product": "CardioCytokineTx",
        "claim": "TRL 5 software subsystem: evidence policy and data adapters validated on public cardiovascular trial, protein, pathway, and registry records.",
        "not_claimed": "Not a medical device. Not prospectively validated in a clinic. Synthetic labels are not clinical outcomes.",
        "gates": GATES,
        "checks": checks,
        "passed": all(checks.values()),
        "splits": splits,
        "leave_one_out": loo,
        "cases": evaluated,
        "synthetic_engine_bands": dict(bands),
        "synthetic_rubric_bands": synthetic.get("rubric_bands"),
        "real_counts": counts,
        "resolved_landmark_pmids": resolved_pmids,
        "real_files": source_files,
        "schema_failures": schema_failures,
    }
    out = ROOT / "data" / "validation"
    out.mkdir(parents=True, exist_ok=True)
    (out / "trl5_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (ROOT / "data" / "graph").mkdir(parents=True, exist_ok=True)
    from app.engine import cypher_for

    (ROOT / "data" / "graph" / "mechanism.cypher").write_text(cypher_for(index), encoding="utf-8")
    print(json.dumps({"passed": report["passed"], "checks": checks, "splits": splits}, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
