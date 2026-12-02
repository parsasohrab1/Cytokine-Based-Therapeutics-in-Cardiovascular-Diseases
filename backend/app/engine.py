"""Explainable translational feasibility engine.

Scores are a documented evidence policy, not a hidden model.
Curated trial outcomes move the score. Registry downloads are shown
on the map and do not change the number, so a failed download cannot
silently retune the decision.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("DATA_DIR", ROOT / "data"))

COMPATIBLE = {
    "prior_mi": {"prior_mi", "stable_cad"},
    "stable_cad": {"stable_cad", "prior_mi"},
    "post_mi": {"post_mi"},
    "stemi": {"stemi"},
    "hfref": {"hfref"},
    "hfpef": {"hfpef"},
    "ckd_cad": {"ckd_cad"},
}
RELATED = {
    "prior_mi": {"post_mi", "ckd_cad", "stemi"},
    "stable_cad": {"post_mi", "ckd_cad"},
    "post_mi": {"stemi", "prior_mi", "stable_cad"},
    "stemi": {"post_mi", "prior_mi"},
    "ckd_cad": {"stable_cad", "prior_mi"},
    "hfref": {"hfpef"},
    "hfpef": {"hfref"},
}
SUPPORT_POINTS = {
    "outcome_rct": 8,
    "biomarker_rct_or_mr": 14,
    "indirect_rct": 6,
    "observational": 7,
    "preclinical_only": -6,
    "context_failure": -8,
    "context_dependent": -4,
    "noncausal_marker": -12,
}
LEVEL_POINTS = {
    "direct_harm": -38,
    "direct_hard_positive": 30,
    "direct_neutral": -12,
    "direct_surrogate": 12,
    "related_harm": -12,
    "related_hard_positive": 14,
    "related_surrogate": 8,
}
MODEL_POINTS = {
    "pig": 5,
    "human_tissue": 5,
    "human_cell": 2,
    "ipsc": 2,
    "rat": 1,
    "mouse": 0,
    "none": 0,
}
PRECEDENCE = [
    "direct_harm",
    "direct_hard_positive",
    "direct_neutral",
    "direct_surrogate",
    "related_harm",
    "related_hard_positive",
    "related_surrogate",
]
CV_WORDS = (
    "myocardial",
    "heart",
    "coronary",
    "atheroscl",
    "infarct",
    "cardiac",
    "hfref",
    "hfpef",
    "mace",
)


def read_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def normalize(value: str) -> str:
    return "".join(ch for ch in (value or "").lower() if ch.isalnum())


def population_relation(protocol_pop: str, trial_pop: str) -> str:
    if trial_pop in COMPATIBLE.get(protocol_pop, {protocol_pop}):
        return "compatible"
    if trial_pop in RELATED.get(protocol_pop, set()):
        return "related"
    return "different"


def band_for(score: float) -> str:
    if score >= 70:
        return "high"
    if score >= 40:
        return "moderate"
    return "low"


@dataclass
class EvidenceIndex:
    cytokines: list = field(default_factory=list)
    bridges: list = field(default_factory=list)
    landmarks: list = field(default_factory=list)
    options: dict = field(default_factory=dict)
    registry: list = field(default_factory=list)
    uniprot: list = field(default_factory=list)
    genes_remote: list = field(default_factory=list)
    opentargets: list = field(default_factory=list)
    reactome: list = field(default_factory=list)
    chembl: list = field(default_factory=list)
    europepmc: list = field(default_factory=list)

    def cytokine(self, symbol: str) -> dict | None:
        for row in self.cytokines:
            if row["symbol"] == symbol:
                return row
        return None

    def bridge(self, symbol: str) -> dict | None:
        for row in self.bridges:
            if row["gene"] == symbol:
                return row
        return None


def load_index(data_dir: Path | None = None) -> EvidenceIndex:
    base = data_dir or DATA
    ref = base / "reference"
    real = base / "real"
    return EvidenceIndex(
        cytokines=read_json(ref / "cytokines.json", []),
        bridges=read_json(ref / "bridges.json", []),
        landmarks=read_json(ref / "landmark_evidence.json", []),
        options=read_json(ref / "options.json", {}),
        registry=read_json(real / "clinical_trials.json", []),
        uniprot=read_json(real / "uniprot.json", []),
        genes_remote=read_json(real / "ncbi_gene.json", []),
        opentargets=read_json(real / "opentargets.json", []),
        reactome=read_json(real / "reactome.json", []),
        chembl=read_json(real / "chembl.json", []),
        europepmc=read_json(real / "europepmc.json", []),
    )


def _drug_hit(protocol: dict, trial: dict) -> bool:
    drug = normalize(protocol.get("drug_name") or "")
    if len(drug) < 5:
        return False
    for raw in trial.get("drugs") or []:
        other = normalize(raw)
        if not other:
            continue
        if drug == other or drug in other or other in drug:
            return True
    return False


def match_trial(protocol: dict, trial: dict) -> dict | None:
    gene_hit = protocol.get("gene") in (trial.get("genes") or [])
    drug_hit = _drug_hit(protocol, trial)
    if drug_hit:
        link = "drug"
    elif gene_hit and trial.get("specificity") == "direct" and protocol.get("action") == trial.get("action"):
        link = "gene_direct"
    elif gene_hit:
        link = "gene_indirect"
    else:
        return None
    relation = population_relation(protocol.get("population", ""), trial.get("population", ""))
    if relation == "different" and link != "drug":
        return None
    if relation == "different" and link == "drug":
        relation = "related"
    return {"link": link, "population_relation": relation, "trial": trial}


def classify_match(match: dict) -> str | None:
    trial = match["trial"]
    relation = match["population_relation"]
    direct_link = match["link"] == "drug" or (
        match["link"] == "gene_direct" and trial.get("specificity") == "direct"
    )
    outcome = trial.get("outcome")
    endpoint = trial.get("endpoint_class")
    if relation == "compatible" and direct_link and outcome == "harm" and endpoint == "hard_cv":
        return "direct_harm"
    if relation == "compatible" and direct_link and outcome == "positive" and endpoint == "hard_cv":
        return "direct_hard_positive"
    if relation == "compatible" and direct_link and outcome == "neutral" and endpoint == "hard_cv":
        return "direct_neutral"
    if relation == "compatible" and direct_link and outcome == "positive" and endpoint == "surrogate":
        return "direct_surrogate"
    if outcome == "harm" and relation == "related" and direct_link:
        return "related_harm"
    if outcome == "positive" and endpoint == "hard_cv" and (relation == "related" or not direct_link):
        return "related_hard_positive"
    if outcome == "positive" and endpoint == "surrogate" and relation in {"compatible", "related"}:
        return "related_surrogate"
    return None


def score_protocol(protocol: dict, index: EvidenceIndex, hide_ids: list[str] | None = None) -> dict:
    hidden = set(hide_ids or [])
    reasons: list[str] = []
    retrieved: list[dict] = []
    levels: list[str] = []
    for trial in index.landmarks:
        if trial.get("id") in hidden:
            continue
        match = match_trial(protocol, trial)
        if not match:
            continue
        level = classify_match(match)
        if not level:
            continue
        levels.append(level)
        retrieved.append(
            {
                "id": trial.get("id"),
                "pmid": trial.get("pmid"),
                "title": trial.get("title"),
                "outcome": trial.get("outcome"),
                "endpoint_class": trial.get("endpoint_class"),
                "population": trial.get("population"),
                "level": level,
                "link": match["link"],
            }
        )

    present = set(levels)
    level = next((name for name in PRECEDENCE if name in present), "none")
    points = LEVEL_POINTS.get(level, 0)
    if level == "direct_surrogate" and "related_hard_positive" in present:
        points += 6
        reasons.append("A related population has a positive hard-outcome trial, added to the surrogate signal (+6).")
    if level != "none":
        reasons.append(f"Best matching human evidence is {level.replace('_', ' ')} ({points:+d}).")
    else:
        reasons.append("No curated human trial matched this gene, drug, and cardiovascular setting (0).")

    score = 34 + points
    bridge = index.bridge(protocol.get("gene", ""))
    bridge_points = 0
    if bridge is None:
        bridge_points = -12
        reasons.append("No translational bridge is curated for this gene (−12).")
    else:
        support = bridge.get("support")
        bridge_points = SUPPORT_POINTS.get(support, 0)
        if support == "context_failure":
            if level == "direct_harm":
                bridge_points = 0
                reasons.append(f"Failure context already covered by the harm trial. {bridge.get('citation')}")
            elif bridge.get("population") and bridge.get("population") != protocol.get("population"):
                bridge_points = -4
                reasons.append("The curated failure is in a different population (−4).")
            else:
                reasons.append(f"Curated context failure for this setting ({bridge_points:+d}). {bridge.get('note')}")
        else:
            reasons.append(f"Bridge '{support}' ({bridge_points:+d}). {bridge.get('note')}")
    score += bridge_points

    model_points = MODEL_POINTS.get(protocol.get("preclinical_model"), 0)
    score += model_points
    if model_points:
        reasons.append(f"Preclinical model '{protocol.get('preclinical_model')}' (+{model_points}).")

    if protocol.get("biomarker_enriched"):
        score += 5
        reasons.append("Population is enriched on the named biomarker (+5).")

    if protocol.get("modality") == "broad_anti_inflammatory" and level != "direct_hard_positive":
        score -= 6
        reasons.append("Broad anti-inflammatory exposure without a positive hard-outcome match (−6).")

    if protocol.get("action") == "activate" and protocol.get("modality") == "recombinant":
        score -= 10
        reasons.append("Cytokine replacement or agonism has no positive cardiovascular outcome in this set (−10).")

    if int(protocol.get("phase") or 0) >= 3 and level != "direct_hard_positive":
        score -= 10
        reasons.append("Phase 3 hard-event ambition without a direct positive outcome trial (−10).")

    score = max(0, min(100, score))
    if protocol.get("endpoint_class") == "surrogate" and score > 68:
        score = 68
        reasons.append("Primary endpoint is a surrogate, so feasibility is capped at 68.")

    if int(protocol.get("phase") or 0) >= 3 and protocol.get("endpoint_class") == "hard_cv":
        sample = int(protocol.get("sample_size") or 0)
        if 0 < sample < 1000:
            reasons.append(
                f"Sample size {sample} is small for a phase 3 hard endpoint. This is a warning, not a score change."
            )

    band = band_for(score)
    text = f"Feasibility {score:.0f}/100 ({band}). " + " ".join(reasons)
    text += " Research decision support only. This is not a clinical recommendation."
    return {
        "feasibility": score,
        "band": band,
        "evidence_level": level,
        "bridge_support": None if bridge is None else bridge.get("support"),
        "bridge_points": bridge_points,
        "retrieved_trials": retrieved,
        "reasons": reasons,
        "explanation": text,
        "explanation_source": "deterministic_evidence_policy",
        "hidden_trial_ids": sorted(hidden),
    }


def fit_score(protocol: dict, index: EvidenceIndex) -> dict:
    mechanism = protocol.get("mechanism_summary") or ""
    mech = 0
    if index.cytokine(protocol.get("gene", "")):
        mech += 10
    if len(mechanism) >= 80:
        mech += 8
    if any(word in mechanism.lower() for word in ("pathway", "receptor", "signaling", "inflammasome", "transcription")):
        mech += 7
    mech = min(25, mech)

    population = protocol.get("population") or ""
    blob = " ".join(
        [
            protocol.get("indication") or "",
            population,
            protocol.get("primary_endpoint") or "",
            mechanism,
        ]
    ).lower()
    if population in COMPATIBLE:
        cv = 25
    elif any(word in blob for word in CV_WORDS):
        cv = 15
    else:
        cv = 0

    clin = 0
    endpoint_class = protocol.get("endpoint_class")
    if endpoint_class == "hard_cv":
        clin += 15
    elif endpoint_class == "surrogate":
        clin += 10
    elif endpoint_class == "mechanistic":
        clin += 4
    if int(protocol.get("phase") or 0) in {2, 3, 4}:
        clin += 5
    if int(protocol.get("sample_size") or 0) >= 100:
        clin += 5
    clin = min(25, clin)

    parts = [
        protocol.get("gene"),
        protocol.get("preclinical_model"),
        protocol.get("biomarker"),
        protocol.get("primary_endpoint"),
        protocol.get("population"),
    ]
    present = sum(1 for part in parts if part and part != "none")
    chain = int(25 * present / 5)
    total = mech + cv + clin + chain
    if total >= 70:
        fit_band = "strong"
    elif total >= 45:
        fit_band = "partial"
    else:
        fit_band = "weak"
    return {
        "fit": total,
        "fit_band": fit_band,
        "scope": "SI-1 From Mechanistic Insights to Clinical Applications",
        "parts": {
            "mechanism": mech,
            "cardiovascular": cv,
            "clinical_application": clin,
            "chain_completeness": chain,
        },
    }


def _blob(value) -> str:
    return json.dumps(value, ensure_ascii=False).lower()


def map_gene(symbol: str, index: EvidenceIndex) -> dict:
    card = index.cytokine(symbol)
    if card is None:
        return {"gene": symbol, "found": False}
    curated = [row for row in index.landmarks if symbol in (row.get("genes") or [])]
    names = [symbol, card.get("name", ""), card.get("uniprot_hint", "")]
    names.extend(card.get("aliases") or [])
    for trial in curated:
        names.extend(trial.get("drugs") or [])
    registry = []
    for row in index.registry:
        text = _blob(row)
        if any(name and name.lower() in text for name in names):
            registry.append(row)
        if len(registry) >= 12:
            break
    uniprot = next((row for row in index.uniprot if row.get("gene") == symbol), None)
    remote = next((row for row in index.genes_remote if row.get("symbol") == symbol), None)
    associations = [row for row in index.opentargets if row.get("symbol") == symbol]
    pathways = []
    for row in index.reactome:
        text = _blob(row)
        if symbol.lower() in text or (card.get("name") or "").lower() in text:
            pathways.append(row)
    molecules = []
    for row in index.chembl:
        text = _blob(row)
        if symbol.lower() in text or (card.get("name") or "").lower() in text:
            molecules.append(row)
    bridge = index.bridge(symbol)
    chain = [{"step": "cytokine", "label": symbol, "detail": card.get("name")}]
    if bridge:
        chain.append({"step": "biomarker", "label": ", ".join(bridge.get("biomarkers") or []), "detail": bridge.get("support")})
        chain.append({"step": "clinical_endpoint", "label": ", ".join(bridge.get("endpoints") or []), "detail": bridge.get("citation")})
    return {
        "gene": symbol,
        "found": True,
        "card": card,
        "uniprot": uniprot,
        "ncbi_gene": remote,
        "bridge": bridge,
        "chain": chain,
        "curated_trials": curated,
        "registry_trials": registry,
        "opentargets": associations[:12],
        "reactome": pathways[:8],
        "chembl": molecules[:8],
    }


def corpus_summary(data_dir: Path | None = None) -> dict:
    base = data_dir or DATA
    synthetic = read_json(base / "synthetic" / "manifest.json", {})
    real = read_json(base / "real" / "manifest.json", {})
    validation = read_json(base / "validation" / "trl5_report.json", {})
    return {"synthetic": synthetic, "real": real, "validation_present": bool(validation), "validation": validation}


def cypher_for(index: EvidenceIndex) -> str:
    lines = ["// Generated mechanism graph for Neo4j. Outcomes stay on Trial nodes.", "MATCH (n) DETACH DELETE n;"]
    for gene in index.cytokines:
        lines.append(
            "MERGE (:Cytokine {symbol: '%s', name: '%s'});"
            % (gene["symbol"], gene["name"].replace("'", ""))
        )
    for bridge in index.bridges:
        lines.append(
            "MATCH (c:Cytokine {symbol: '%s'}) MERGE (b:Bridge {gene: '%s', support: '%s'}) MERGE (c)-[:BRIDGES]->(b);"
            % (bridge["gene"], bridge["gene"], bridge["support"])
        )
    for trial in index.landmarks:
        lines.append(
            "MERGE (t:Trial {id: '%s', outcome: '%s', population: '%s'});"
            % (trial["id"], trial["outcome"], trial["population"])
        )
        for gene in trial.get("genes") or []:
            lines.append(
                "MATCH (c:Cytokine {symbol: '%s'}), (t:Trial {id: '%s'}) MERGE (c)-[:EVIDENCE]->(t);"
                % (gene, trial["id"])
            )
    return "\n".join(lines) + "\n"
