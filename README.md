# CardioCytokineTx

پلتفرم ثبت پیش‌نگرِ پروتکل ترجمانی برای ویژهٔ «Cytokine-Based Therapeutics in Cardiovascular Diseases». مسیر مکانیسم ← بیومارکر ← نقطهٔ پایانی بالینی به‌عنوان یک شیء نسخه‌دار ذخیره می‌شود و امکان‌سنجی آن با شواهد منتشرشده توضیح داده می‌شود. این نرم‌افزار ابزار تصمیم پژوهشی است، نه دستگاه پزشکی و نه توصیهٔ درمانی.

CardioCytokineTx turns a cytokine mechanism into a citable pre-registration: gene, drug, preclinical model, biomarker, population, and clinical endpoint. A deterministic evidence policy then scores translational feasibility against curated cardiovascular trial outcomes. Downloaded registry, protein, pathway, and target-association records are shown beside the score and do not silently change it.

## What is validated

Technology readiness claimed here is **TRL 5 for the software subsystem**: the scoring policy, the public-data adapters, and the registration workflow run together on real biomedical records and on a fixed evaluation set. On this snapshot the gates pass: landmark bands 10/10, novel bands 14/14, 307 registry records, 14 reviewed UniProt proteins. Hiding the CANTOS trial drops its protocol from high (82) to moderate (56). Details are in `data/validation/trl5_report.json`. That report is not a clinical trial and not a prospective validation.

The score is an evidence policy with published reasons. It is not a hidden language-model grade. Removing a landmark trial (leave-one-out) changes the score, which is the intended sensitivity.

## Stack

| Piece | Role |
| --- | --- |
| Next.js + TypeScript | Registration, mapper, editor dashboard |
| FastAPI | Protocol API, scoring, export, erasure |
| PostgreSQL | Protocol store when `DATABASE_URL` is set |
| SQLite | Local default (`data/app.db`) |
| Redis | Optional 20-second dashboard cache |
| Neo4j | Optional. `data/graph/mechanism.cypher` loads the mechanism graph (`docker compose --profile graph up`) |

## Layout

```
backend/app          API and evidence engine
frontend             Next.js workflow
data/reference       Catalog, bridges, curated trial outcomes
data/real            Downloaded public records + manifest
data/synthetic       Generated corpus + independent rubric labels
data/evaluation      Landmark and novel protocols with expected bands
data/validation      TRL-5 report
scripts              Download, synthetic generation, validation
```

## Run locally

```bash
python scripts/download_real_data.py
python scripts/generate_synthetic_data.py
pip install -r backend/requirements.txt
python scripts/validate_trl5.py
cd backend && uvicorn app.main:app --port 8000
```

In another shell:

```bash
cd frontend && npm install && npm run dev
```

Open `http://127.0.0.1:3000`. The demo ORCID `9000-0000-0000-0018` passes the checksum and is not a real researcher.

Docker, once the images are available:

```bash
docker compose up --build
```

## Registration object

`POST /api/v1/protocols` stores version 1. `PUT` writes the next version and rescores. `GET /api/v1/protocols/{id}/export` returns a citation object. `DELETE` erases the protocol, its versions, and its scores.

Feasibility bands: high ≥ 70, moderate ≥ 40, otherwise low. A surrogate primary endpoint is capped at 68. Fit (0–100) is a separate special-issue score for a complete mechanism-to-clinic chain.

## Data

Real records are fetched from ClinicalTrials.gov, UniProt, MyGene.info, Open Targets, Reactome, ChEMBL, and Europe PMC. The manifest records counts, timestamps, and file hashes. Outcome labels are curated in `data/reference/landmark_evidence.json` and only their bibliographic fields are refreshed from Europe PMC when the title matches.

Synthetic protocols, mechanistic studies, and biomarker panels are produced by `scripts/generate_synthetic_data.py` with seed `20261202`. Their `rubric_band` is a separate labeling function, not the engine output.

Upstream terms: ClinicalTrials.gov public domain, UniProt CC BY 4.0, Reactome CC BY 4.0, ChEMBL CC BY-SA 3.0. Abstracts are not copied. Registry summaries are truncated.

## Tests

```bash
pytest -q
```

## Commercial path

Researcher subscription for pre-registration and fit scoring, an organization license for cardiovascular biotechs screening cytokine targets against the evidence graph, and a publisher API for the special-issue editor dashboard. The same API already exposes map, score, dashboard, and citation export.
