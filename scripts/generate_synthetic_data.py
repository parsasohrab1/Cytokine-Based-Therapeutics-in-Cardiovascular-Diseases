"""Build a deterministic synthetic corpus. Labels come from a short rubric,
not from the feasibility engine, so agreement is a consistency check only.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "data" / "reference"
OUT = ROOT / "data" / "synthetic"
SEED = 20261202


def check_digit(base15: str) -> str:
    total = 0
    for char in base15:
        total = (total + int(char)) * 2
    result = (12 - (total % 11)) % 11
    return "X" if result == 10 else str(result)


def synthetic_orcid(serial: int) -> str:
    base = f"9000000000{serial:05d}"
    full = base + check_digit(base)
    return f"{full[0:4]}-{full[4:8]}-{full[8:12]}-{full[12:16]}"


def rubric(protocol: dict) -> str:
    gene = protocol["gene"]
    population = protocol["population"]
    drug = (protocol.get("drug_name") or "").lower()
    if gene == "TNF" and population == "hfref":
        return "low"
    if gene == "CRP" or protocol["modality"] == "broad_anti_inflammatory":
        return "low"
    if protocol["action"] == "activate":
        return "low"
    if (
        gene == "IL1B"
        and population in {"prior_mi", "stable_cad"}
        and protocol["endpoint_class"] == "hard_cv"
        and protocol["action"] == "inhibit"
        and protocol["phase"] >= 2
    ):
        return "high"
    if gene == "NLRP3" and "colchicine" in drug and protocol["endpoint_class"] == "hard_cv":
        return "high"
    if protocol["phase"] >= 3 and protocol["preclinical_model"] in {"mouse", "rat", "human_cell", "none"} and gene != "IL1B":
        return "low"
    if protocol["endpoint_class"] == "surrogate":
        return "moderate"
    if gene in {"IL18", "CCL2", "IL6", "IL6R", "IL1RN"}:
        return "moderate"
    return "low"


def main() -> None:
    cytokines = json.loads((REF / "cytokines.json").read_text(encoding="utf-8"))
    options = json.loads((REF / "options.json").read_text(encoding="utf-8"))
    genes = [row["symbol"] for row in cytokines]
    populations = [row["id"] for row in options["populations"]]
    models = [row["id"] for row in options["models"]]
    endpoints = [row["id"] for row in options["endpoint_classes"]]
    biomarkers = options["biomarkers"]
    modalities = [row["id"] for row in options["modalities"]]
    rng = random.Random(SEED)
    drugs = {
        "IL1B": ["canakinumab", "cardio-il1b-mab", "anakinra"],
        "IL6": ["ziltivekimab", "new-il6-mab"],
        "IL6R": ["tocilizumab", "new-il6r-mab"],
        "TNF": ["infliximab", "etanercept", "new-tnf-mab"],
        "NLRP3": ["colchicine", "selnostril"],
        "CRP": ["methotrexate"],
        "IL10": ["recombinant-il10"],
        "IL18": ["il18-mab-candidate"],
        "CCL2": ["ccl2-mab-candidate"],
        "CXCL8": ["il8-mab-candidate"],
        "IL17A": ["il17-mab-candidate"],
        "TGFB1": ["tgfb-inhibitor-candidate"],
        "IL1RN": ["anakinra"],
        "IL1A": ["il1a-mab-candidate"],
    }
    forced = [
        ("IL1B", "prior_mi", "canakinumab", "antibody", "inhibit", "pig", "hs-CRP", True, "hard_cv", 3),
        ("TNF", "hfref", "infliximab", "antibody", "inhibit", "human_tissue", "TNF", False, "hard_cv", 2),
        ("IL6", "ckd_cad", "ziltivekimab", "antibody", "inhibit", "human_cell", "hs-CRP", True, "surrogate", 2),
        ("NLRP3", "post_mi", "colchicine", "small_molecule", "inhibit", "human_tissue", "CRP", False, "hard_cv", 3),
        ("CRP", "prior_mi", "methotrexate", "broad_anti_inflammatory", "inhibit", "mouse", "hs-CRP", False, "hard_cv", 3),
        ("IL18", "stable_cad", "il18-mab-candidate", "antibody", "inhibit", "mouse", "IL-18", False, "surrogate", 2),
        ("IL10", "hfref", "recombinant-il10", "recombinant", "activate", "mouse", "IL-10", False, "hard_cv", 2),
        ("CCL2", "post_mi", "ccl2-mab-candidate", "antibody", "inhibit", "human_tissue", "CCL2", False, "surrogate", 2),
    ]
    protocols = []
    specs = list(forced)
    while len(specs) < 120:
        gene = rng.choice(genes)
        specs.append(
            (
                gene,
                rng.choice(populations),
                rng.choice(drugs.get(gene, ["candidate-modulator"])),
                rng.choice(modalities),
                rng.choice(["inhibit", "inhibit", "activate"]),
                rng.choice(models),
                rng.choice(biomarkers),
                rng.choice([True, False, False]),
                rng.choice(endpoints),
                rng.choice([1, 2, 2, 3]),
            )
        )
    for index, spec in enumerate(specs, start=1):
        gene, population, drug, modality, action, model, biomarker, enriched, endpoint, phase = spec
        name = next(row["name"] for row in cytokines if row["symbol"] == gene)
        mechanism = (
            f"{name} signaling is the proposed driver in this {population.replace('_', ' ')} model. "
            "The chain runs from the cytokine through a biomarker to a clinical readout."
        )
        protocol = {
            "title": f"Synthetic protocol {index:03d}: {gene} in {population}",
            "gene": gene,
            "drug_name": drug,
            "modality": modality,
            "action": action,
            "indication": population.replace("_", " "),
            "population": population,
            "preclinical_model": model,
            "biomarker": biomarker,
            "biomarker_enriched": enriched,
            "primary_endpoint": "MACE" if endpoint == "hard_cv" else "Biomarker or imaging change",
            "endpoint_class": endpoint,
            "phase": phase,
            "sample_size": {1: 40, 2: 160, 3: 4000}[phase],
            "mechanism_summary": mechanism,
            "inclusion_criteria": "Adults in the named cardiovascular setting",
            "exclusion_criteria": "Active infection",
            "orcid": synthetic_orcid(index),
            "consent_research": True,
            "investigator_name": f"Synthetic Investigator {index}",
        }
        protocols.append(
            {
                "protocol_id": f"SYN-{index:04d}",
                "origin": "synthetic",
                "rubric_band": rubric(protocol),
                "protocol": protocol,
            }
        )

    studies = []
    readouts = ["ejection fraction", "infarct size", "CRP", "IL-6 transcript", "fibrosis fraction", "cell death"]
    species = ["mouse", "rat", "pig", "human_cell", "human_tissue"]
    for index in range(1, 181):
        gene = rng.choice(genes)
        direction = rng.choice(["decrease", "increase", "decrease"])
        studies.append(
            {
                "study_id": f"MECH-{index:04d}",
                "synthetic": True,
                "gene": gene,
                "species": rng.choice(species),
                "model": rng.choice(["LAD ligation", "ApoE knockout", "TAC", "iPSC-CM hypoxia", "HUVEC activation"]),
                "readout": rng.choice(readouts),
                "direction": direction,
                "effect_size": round(rng.uniform(0.15, 1.8), 2),
                "n_per_arm": rng.choice([6, 8, 10, 12]),
                "year": rng.randint(2008, 2025),
                "quality_score": rng.randint(1, 5),
            }
        )

    panels = []
    for index in range(1, 61):
        gene = rng.choice(genes)
        panels.append(
            {
                "panel_id": f"BIO-{index:03d}",
                "synthetic": True,
                "gene": gene,
                "biomarker": rng.choice(biomarkers),
                "matrix": rng.choice(["serum", "plasma", "tissue"]),
                "assay": rng.choice(["ELISA", "PEA", "MSD", "SIMOA"]),
                "cv_percent": round(rng.uniform(3.0, 18.0), 1),
                "evidence_level": rng.choice(["cohort", "pilot", "assay_only"]),
            }
        )

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "protocols.json").write_text(json.dumps(protocols, indent=2), encoding="utf-8")
    (OUT / "mechanistic_studies.json").write_text(json.dumps(studies, indent=2), encoding="utf-8")
    (OUT / "biomarker_panels.json").write_text(json.dumps(panels, indent=2), encoding="utf-8")
    bands: dict[str, int] = {}
    for row in protocols:
        bands[row["rubric_band"]] = bands.get(row["rubric_band"], 0) + 1
    manifest = {
        "seed": SEED,
        "synthetic": True,
        "protocols": len(protocols),
        "mechanistic_studies": len(studies),
        "biomarker_panels": len(panels),
        "rubric_bands": bands,
        "label_note": "rubric_band is an independent labeling function, not the output of the feasibility engine.",
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
