# SRS — CardioCytokineTx

## 1. Mechanistic-to-clinical mapper

`GET /api/v1/map/{gene}` returns the cytokine card, the curated biomarker bridge, curated trials, ClinicalTrials.gov hits, the UniProt record, MyGene summary, Open Targets cardiovascular associations, Reactome search hits, and ChEMBL molecules.

## 2. Translational protocol pre-registration

`POST /api/v1/protocols` accepts gene, drug, modality, action, population, preclinical model, biomarker, enrichment flag, endpoint class, phase, sample size, mechanism text, inclusion, exclusion, ORCID, and research-storage consent.

The ORCID must pass ISO 7064 Mod 11-2. Consent must be true. Catalog fields must match `data/reference`. The identifier looks like `CCT-` plus eight hex characters. Synthetic seeds use `SYN-`.

`PUT` creates the next version and keeps the previous payload. `DELETE` erases the row, versions, and scores.

## 3. Feasibility scorer

`score_protocol` in `backend/app/engine.py` is the specification.

Base score 34. The best matching curated trial adds or subtracts a fixed amount (direct harm −38, direct hard-outcome success +30, direct neutral −12, direct surrogate +12, related hard success +14, related surrogate +8). A biomarker bridge, the preclinical model, enrichment, broad anti-inflammatory exposure, cytokine agonism, and a phase-3 jump without a direct positive outcome trial each add a documented adjustment. Surrogate primaries cap the score at 68.

Bands: high ≥ 70, moderate ≥ 40, low below 40. Every score returns the retrieved trials and the sentences that produced the number. Registry downloads are not used as outcome labels.

Population compatibility is explicit: prior MI and stable CAD transfer to each other; STEMI, recent MI, HFrEF, HFpEF, and CKD-plus-atherosclerosis do not silently inherit a different setting’s hard-outcome trial as if it were the same trial.

## 4. Special-issue fit

Four parts, 25 points each: cytokine mechanism text, cardiovascular setting, clinical application, and chain completeness (gene, model, biomarker, endpoint, population). Strong fit ≥ 70.

## 5. Editor dashboard

`GET /api/v1/dashboard` returns counts by band, counts by gene, mean feasibility, mean fit, and the low-feasibility count. Redis caches this for 20 seconds when `REDIS_URL` answers. Otherwise the API computes it.

## 6. Non-functional

- FastAPI, SQLAlchemy, SQLite default, PostgreSQL via `DATABASE_URL`.
- Neo4j is fed by `data/graph/mechanism.cypher`, generated during validation. The score does not depend on Neo4j being up.
- CORS is open for the local Next.js app.
- Personal data is the ORCID and an optional name. Export and erasure are implemented.
- WCAG intent: text contrast on the paper background, visible focus, labeled controls, no information conveyed by color alone (band text is present).
- Explanation source is `deterministic_evidence_policy`. No outbound model call is required to score.

## 7. Acceptance

`pytest` and `python scripts/validate_trl5.py` pass on the committed data snapshot. Landmark band accuracy is at least 0.80. Novel band accuracy is at least 0.75. At least 25 registry trials, 8 UniProt records, and 7 resolved landmark PMIDs are present.
