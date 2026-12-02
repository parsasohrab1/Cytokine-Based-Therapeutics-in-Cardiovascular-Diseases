from fastapi.testclient import TestClient

from app.main import app
from app.orcid import format_orcid

DEMO = format_orcid("900000000000099")


def protocol(gene: str = "IL1B", population: str = "prior_mi", drug: str = "cardio-il1b-mab") -> dict:
    return {
        "title": "API test protocol for IL-1 beta after prior infarction",
        "gene": gene,
        "drug_name": drug,
        "modality": "antibody",
        "action": "inhibit",
        "indication": "Prior myocardial infarction",
        "population": population,
        "preclinical_model": "pig",
        "biomarker": "hs-CRP",
        "biomarker_enriched": True,
        "primary_endpoint": "MACE",
        "endpoint_class": "hard_cv",
        "phase": 3,
        "sample_size": 6000,
        "mechanism_summary": "IL-1β signaling through the receptor raises CRP. This registered protocol connects that mechanism to a hard cardiovascular endpoint.",
        "inclusion_criteria": "Prior MI",
        "exclusion_criteria": "Infection",
        "orcid": DEMO,
        "consent_research": True,
        "investigator_name": "Test Investigator",
    }


def test_health_and_options():
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["counts"]["landmarks"] >= 9
        options = client.get("/api/v1/options")
        assert any(row["symbol"] == "IL6" for row in options.json()["genes"])


def test_register_export_version_and_erase():
    with TestClient(app) as client:
        created = client.post("/api/v1/protocols", json=protocol())
        assert created.status_code == 201, created.text
        body = created.json()
        assert body["score"]["feasibility_detail"]["band"] == "high"
        assert body["score"]["fit_detail"]["fit"] >= 70
        identifier = body["id"]
        exported = client.get(f"/api/v1/protocols/{identifier}/export")
        assert exported.json()["@type"] == "TranslationalProtocolPreRegistration"
        revised = protocol()
        revised["title"] = "API test protocol revised after internal review"
        updated = client.put(f"/api/v1/protocols/{identifier}", json=revised)
        assert updated.status_code == 200
        assert updated.json()["version"] == 2
        removed = client.delete(f"/api/v1/protocols/{identifier}")
        assert removed.status_code == 204
        missing = client.get(f"/api/v1/protocols/{identifier}")
        assert missing.status_code == 404


def test_bad_orcid_is_rejected():
    with TestClient(app) as client:
        body = protocol()
        body["orcid"] = "0000-0002-1825-0098"
        response = client.post("/api/v1/protocols", json=body)
        assert response.status_code == 422


def test_preview_and_dashboard():
    with TestClient(app) as client:
        preview = client.post("/api/v1/score/preview", json=protocol(gene="TNF", population="hfref", drug="infliximab"))
        assert preview.status_code == 200
        assert preview.json()["feasibility_detail"]["band"] == "low"
        board = client.get("/api/v1/dashboard")
        assert board.status_code == 200
        assert "by_band" in board.json()
