"""HTTP API for translational protocol pre-registration."""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from app.engine import DATA, corpus_summary, cypher_for, fit_score, load_index, map_gene, score_protocol
from app.orcid import is_valid
from app.store import (
    create_protocol,
    dashboard,
    delete_protocol,
    get_protocol,
    init_db,
    list_protocols,
    seed_if_empty,
    update_protocol,
    versions,
)

INDEX = None


def index():
    global INDEX
    if INDEX is None:
        INDEX = load_index()
    return INDEX


def redis_client():
    url = os.environ.get("REDIS_URL", "").strip()
    if not url:
        return None
    try:
        import redis

        client = redis.Redis.from_url(url, socket_connect_timeout=0.4)
        client.ping()
        return client
    except Exception:
        return None


def cached_dashboard() -> dict:
    client = redis_client()
    if client is not None:
        hit = client.get("cct:dashboard")
        if hit:
            return json.loads(hit)
    body = dashboard()
    if client is not None:
        client.setex("cct:dashboard", 20, json.dumps(body))
    return body


def bust_dashboard() -> None:
    client = redis_client()
    if client is not None:
        try:
            client.delete("cct:dashboard")
        except Exception:
            return


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    seed_if_empty()
    index()
    yield


app = FastAPI(
    title="CardioCytokineTx",
    version="1.0.0",
    summary="Translational protocol pre-registration for cytokine therapeutics in cardiovascular disease.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ProtocolIn(BaseModel):
    title: str = Field(min_length=10, max_length=300)
    gene: str
    drug_name: str = ""
    modality: str
    action: str
    indication: str = Field(min_length=3, max_length=300)
    population: str
    preclinical_model: str
    biomarker: str
    biomarker_enriched: bool = False
    primary_endpoint: str = Field(min_length=3, max_length=300)
    endpoint_class: str
    phase: int = Field(ge=1, le=4)
    sample_size: int = Field(ge=0, le=100000)
    mechanism_summary: str = Field(min_length=40, max_length=4000)
    inclusion_criteria: str = ""
    exclusion_criteria: str = ""
    orcid: str
    consent_research: bool
    investigator_name: str = ""

    @field_validator("orcid")
    @classmethod
    def _orcid(cls, value: str) -> str:
        if not is_valid(value):
            raise ValueError("ORCID failed the ISO 7064 check digit.")
        compact = value.upper().replace(" ", "").replace("-", "")
        return f"{compact[0:4]}-{compact[4:8]}-{compact[8:12]}-{compact[12:16]}"

    @field_validator("consent_research")
    @classmethod
    def _consent(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("Research storage consent is required.")
        return value


def _check_catalog(payload: dict) -> None:
    idx = index()
    genes = {row["symbol"] for row in idx.cytokines}
    populations = {row["id"] for row in idx.options.get("populations", [])}
    modalities = {row["id"] for row in idx.options.get("modalities", [])}
    actions = {row["id"] for row in idx.options.get("actions", [])}
    models = {row["id"] for row in idx.options.get("models", [])}
    endpoints = {row["id"] for row in idx.options.get("endpoint_classes", [])}
    biomarkers = set(idx.options.get("biomarkers", []))
    problems = []
    if payload["gene"] not in genes:
        problems.append("gene is outside the cytokine catalog")
    if payload["population"] not in populations:
        problems.append("population is not a supported cardiovascular setting")
    if payload["modality"] not in modalities:
        problems.append("modality is not supported")
    if payload["action"] not in actions:
        problems.append("action is not supported")
    if payload["preclinical_model"] not in models:
        problems.append("preclinical model is not supported")
    if payload["endpoint_class"] not in endpoints:
        problems.append("endpoint class is not supported")
    if payload["biomarker"] not in biomarkers:
        problems.append("biomarker is not in the catalog")
    if problems:
        raise HTTPException(status_code=422, detail="; ".join(problems))


@app.get("/health")
def health():
    idx = index()
    return {
        "status": "ok",
        "product": "CardioCytokineTx",
        "database": "postgres" if database_kind() == "postgres" else "sqlite",
        "redis": redis_client() is not None,
        "counts": {
            "cytokines": len(idx.cytokines),
            "landmarks": len(idx.landmarks),
            "registry_trials": len(idx.registry),
            "uniprot": len(idx.uniprot),
            "opentargets": len(idx.opentargets),
            "reactome": len(idx.reactome),
            "chembl": len(idx.chembl),
        },
    }


def database_kind() -> str:
    url = os.environ.get("DATABASE_URL", "")
    return "postgres" if url.startswith("postgres") else "sqlite"


@app.get("/api/v1/privacy")
def privacy():
    return {
        "controller": "CardioCytokineTx research prototype",
        "purpose": "Store a translational protocol pre-registration and its feasibility score.",
        "personal_data": ["ORCID iD", "optional investigator name"],
        "rights": ["export", "erasure"],
        "erasure": "DELETE /api/v1/protocols/{id} removes the protocol, versions, and scores.",
        "not_a_medical_device": True,
    }


@app.get("/api/v1/options")
def options():
    idx = index()
    return {
        "genes": idx.cytokines,
        "populations": idx.options.get("populations", []),
        "modalities": idx.options.get("modalities", []),
        "actions": idx.options.get("actions", []),
        "models": idx.options.get("models", []),
        "endpoint_classes": idx.options.get("endpoint_classes", []),
        "biomarkers": idx.options.get("biomarkers", []),
    }


@app.get("/api/v1/map/{gene}")
def mapping(gene: str):
    body = map_gene(gene.upper(), index())
    if not body.get("found"):
        raise HTTPException(status_code=404, detail="Gene is not in the cytokine catalog.")
    return body


@app.post("/api/v1/score/preview")
def preview(body: ProtocolIn):
    payload = body.model_dump()
    _check_catalog(payload)
    idx = index()
    return {"feasibility_detail": score_protocol(payload, idx), "fit_detail": fit_score(payload, idx)}


@app.post("/api/v1/protocols", status_code=201)
def post_protocol(body: ProtocolIn):
    payload = body.model_dump()
    _check_catalog(payload)
    created = create_protocol(payload)
    bust_dashboard()
    return created


@app.get("/api/v1/protocols")
def get_protocols(gene: str | None = None, band: str | None = None):
    return {"items": list_protocols(gene=gene, band=band)}


@app.get("/api/v1/protocols/{protocol_id}")
def one_protocol(protocol_id: str):
    found = get_protocol(protocol_id)
    if not found:
        raise HTTPException(status_code=404, detail="Protocol not found.")
    found["versions"] = versions(protocol_id)
    return found


@app.put("/api/v1/protocols/{protocol_id}")
def put_protocol(protocol_id: str, body: ProtocolIn):
    if get_protocol(protocol_id) is None:
        raise HTTPException(status_code=404, detail="Protocol not found.")
    payload = body.model_dump()
    _check_catalog(payload)
    updated = update_protocol(protocol_id, payload)
    bust_dashboard()
    return updated


@app.delete("/api/v1/protocols/{protocol_id}", status_code=204)
def remove_protocol(protocol_id: str):
    if not delete_protocol(protocol_id):
        raise HTTPException(status_code=404, detail="Protocol not found.")
    bust_dashboard()


@app.get("/api/v1/protocols/{protocol_id}/export")
def export_protocol(protocol_id: str):
    found = get_protocol(protocol_id)
    if not found:
        raise HTTPException(status_code=404, detail="Protocol not found.")
    score = found.get("score") or {}
    detail = score.get("feasibility_detail") or {}
    return {
        "@type": "TranslationalProtocolPreRegistration",
        "identifier": found["id"],
        "version": found["version"],
        "dateCreated": found["created_at"],
        "dateModified": found["updated_at"],
        "creator": {"orcid": found["orcid"], "name": found["protocol"].get("investigator_name", "")},
        "name": found["protocol"].get("title"),
        "about": {
            "gene": found["protocol"].get("gene"),
            "population": found["protocol"].get("population"),
            "primaryEndpoint": found["protocol"].get("primary_endpoint"),
        },
        "feasibility": {"value": detail.get("feasibility"), "band": detail.get("band")},
        "fit": score.get("fit_detail"),
        "versions": versions(protocol_id),
    }


@app.get("/api/v1/dashboard")
def editor_dashboard():
    return cached_dashboard()


@app.get("/api/v1/evidence/trials")
def trials(gene: str | None = None, limit: int = 40):
    idx = index()
    rows = idx.registry
    if gene:
        token = gene.lower()
        rows = [row for row in rows if token in json.dumps(row).lower()]
    return {"count": len(rows), "items": rows[: max(1, min(limit, 100))]}


@app.get("/api/v1/evidence/landmarks")
def landmarks():
    return {"items": index().landmarks}


@app.get("/api/v1/corpus")
def corpus():
    return corpus_summary()


@app.get("/api/v1/validation")
def validation():
    path = DATA / "validation" / "trl5_report.json"
    if not path.exists():
        return {"status": "not_generated"}
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/api/v1/graph/cypher")
def cypher():
    return {"cypher": cypher_for(index())}
