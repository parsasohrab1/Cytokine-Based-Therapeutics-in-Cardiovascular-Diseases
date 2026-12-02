import json
from pathlib import Path

from app.engine import fit_score, load_index, map_gene, score_protocol
from app.orcid import format_orcid, is_valid

ROOT = Path(__file__).resolve().parents[2]


def index():
    return load_index(ROOT / "data")


def test_josiah_carberry_orcid_checksum():
    assert is_valid("0000-0002-1825-0097")
    assert is_valid("0000000218250097")
    assert not is_valid("0000-0002-1825-0098")


def test_synthetic_orcid_roundtrip():
    assert is_valid(format_orcid("900000000000001"))


def test_landmark_and_novel_bands():
    idx = index()
    cases = json.loads((ROOT / "data" / "evaluation" / "protocols.json").read_text(encoding="utf-8"))
    misses = []
    for case in cases:
        scored = score_protocol(case["protocol"], idx)
        if scored["band"] != case["expected_band"]:
            misses.append(f"{case['id']} expected {case['expected_band']} got {scored['band']} ({scored['feasibility']})")
    assert misses == []


def test_leave_one_out_cantos_changes_the_score():
    idx = index()
    cases = json.loads((ROOT / "data" / "evaluation" / "protocols.json").read_text(encoding="utf-8"))
    cantos = next(row for row in cases if row["id"] == "LM-CANTOS")
    full = score_protocol(cantos["protocol"], idx)
    hidden = score_protocol(cantos["protocol"], idx, hide_ids=["CANTOS"])
    assert full["band"] == "high"
    assert hidden["feasibility"] < full["feasibility"]
    assert "CANTOS" in [item["id"] for item in full["retrieved_trials"]]


def test_tnf_heart_failure_is_low_and_explains_harm():
    idx = index()
    cases = json.loads((ROOT / "data" / "evaluation" / "protocols.json").read_text(encoding="utf-8"))
    attach = next(row for row in cases if row["id"] == "LM-ATTACH")
    scored = score_protocol(attach["protocol"], idx)
    assert scored["band"] == "low"
    assert scored["evidence_level"] == "direct_harm"


def test_fit_is_high_for_a_complete_chain_and_lower_without_one():
    idx = index()
    cases = json.loads((ROOT / "data" / "evaluation" / "protocols.json").read_text(encoding="utf-8"))
    full = fit_score(next(row for row in cases if row["id"] == "LM-CANTOS")["protocol"], idx)
    thin = {
        "gene": "IL17A",
        "mechanism_summary": "Short.",
        "population": "",
        "indication": "arthritis",
        "primary_endpoint": "",
        "endpoint_class": "mechanistic",
        "phase": 1,
        "sample_size": 8,
        "preclinical_model": "mouse",
        "biomarker": "none",
    }
    low = fit_score(thin, idx)
    assert full["fit"] >= 80
    assert full["fit"] > low["fit"]


def test_mapper_returns_curated_il1b_trial():
    mapped = map_gene("IL1B", index())
    assert mapped["found"] is True
    assert any(row["id"] == "CANTOS" for row in mapped["curated_trials"])
    assert mapped["chain"][0]["step"] == "cytokine"
