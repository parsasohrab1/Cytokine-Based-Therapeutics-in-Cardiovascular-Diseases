"""Download public biomedical records used by the mapper.

Curated trial outcomes in data/reference/landmark_evidence.json are not
invented by this script. The script only attaches bibliographic fields
when Europe PMC returns a title that contains the required tokens.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "data" / "real"
REF = ROOT / "data" / "reference"
UA = "CardioCytokineTx/1.0 (research prototype; bibliographic metadata)"

GENES = [
    "IL1B",
    "IL1A",
    "IL1RN",
    "IL6",
    "IL6R",
    "TNF",
    "IL18",
    "IL10",
    "TGFB1",
    "CRP",
    "NLRP3",
    "CCL2",
    "CXCL8",
    "IL17A",
]

RESOLVE = {
    "CANTOS": {"pmid": "28845751", "title_must_contain": ["Canakinumab"]},
    "CIRT": {"pmid": "30415610", "title_must_contain": ["Methotrexate"]},
    "COLCOT": {"pmid": "31733140", "title_must_contain": ["Colchicine"]},
    "LODOCO2": {"pmid": "32865380", "title_must_contain": ["Colchicine"]},
    "RESCUE": {"pmid": "34015342", "title_must_contain": ["ziltivekimab"]},
    "ATTACH": {
        "doi": "10.1161/01.CIR.0000077913.60364.D2",
        "title_query": 'TITLE:"anti-TNF Therapy Against Congestive Heart Failure"',
        "title_must_contain": ["infliximab", "heart failure"],
    },
    "RENEWAL": {
        "doi": "10.1161/01.CIR.0000124490.27666.B2",
        "title_query": 'TITLE:"Randomized Etanercept Worldwide Evaluation"',
        "title_must_contain": ["Etanercept"],
    },
    "VCUART": {
        "pmid": "20451681",
        "title_query": 'TITLE:"Interleukin-1 blockade with anakinra to prevent adverse cardiac remodeling"',
        "title_must_contain": ["anakinra", "remodeling"],
        "title_must_not_contain": ["rationale and design"],
    },
    "ASSAIL": {
        "title_query": 'TITLE:"Interleukin-6 Receptor Inhibition" AND TITLE:"Myocardial"',
        "title_must_contain": ["Interleukin-6"],
    },
}

TRIAL_QUERIES = [
    "canakinumab",
    "anakinra heart",
    "infliximab heart failure",
    "etanercept heart failure",
    "ziltivekimab",
    "tocilizumab myocardial",
    "colchicine myocardial infarction",
    "methotrexate myocardial infarction",
    "interleukin-1 cardiovascular",
    "interleukin-6 cardiovascular",
    "NLRP3 heart",
]


def fetch(url: str, method: str = "GET", payload: dict | None = None, timeout: int = 45) -> dict | list | str:
    data = None
    headers = {"User-Agent": UA, "Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    last_error = None
    for attempt in range(3):
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
            time.sleep(0.15)
            text = raw.decode("utf-8", errors="replace")
            if "application/json" in (response.headers.get("Content-Type") or "") or text[:1] in "{[":
                return json.loads(text)
            return text
        except Exception as exc:  # noqa: BLE001 - keep partial downloads
            last_error = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{url} failed: {last_error}")


def europe_search(query: str, page_size: int = 5) -> list[dict]:
    url = (
        "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query="
        + urllib.parse.quote(query)
        + f"&format=json&pageSize={page_size}&resultType=lite"
    )
    body = fetch(url)
    return body.get("resultList", {}).get("result", []) if isinstance(body, dict) else []


def title_ok(title: str, tokens: list[str], blocked: list[str] | None = None) -> bool:
    haystack = (title or "").lower()
    if any(token.lower() in haystack for token in (blocked or [])):
        return False
    return all(token.lower() in haystack for token in tokens)


def pick_hit(hits: list[dict], tokens: list[str], blocked: list[str] | None = None) -> dict | None:
    for hit in hits:
        if title_ok(hit.get("title") or "", tokens, blocked):
            return hit
    return None


def resolve_landmarks() -> list[dict]:
    rows = json.loads((REF / "landmark_evidence.json").read_text(encoding="utf-8"))
    resolved_hits = []
    for row in rows:
        spec = RESOLVE.get(row["id"], {})
        tokens = spec.get("title_must_contain", [])
        blocked = spec.get("title_must_not_contain", [])
        hit = None
        try:
            if spec.get("pmid"):
                hit = pick_hit(europe_search(f"EXT_ID:{spec['pmid']} AND SRC:MED"), tokens, blocked)
            if hit is None and spec.get("doi"):
                hit = pick_hit(europe_search(f"DOI:{spec['doi']}"), tokens, blocked)
            if hit is None and spec.get("title_query"):
                hit = pick_hit(europe_search(spec["title_query"], page_size=8), tokens, blocked)
        except Exception as exc:  # noqa: BLE001
            row["resolution_error"] = str(exc)
        if hit:
            row["pmid"] = str(hit.get("pmid") or row.get("pmid") or "")
            row["doi"] = hit.get("doi") or row.get("doi") or ""
            row["title"] = hit.get("title") or row.get("title")
            row["year"] = int(hit.get("pubYear") or row.get("year") or 0)
            row["journal"] = hit.get("journalTitle") or ""
            row["resolved_from"] = "europepmc"
            row.pop("resolution_error", None)
            resolved_hits.append(
                {
                    "landmark_id": row["id"],
                    "pmid": row["pmid"],
                    "doi": row["doi"],
                    "title": row["title"],
                    "year": row["year"],
                    "journal": row["journal"],
                    "source": "Europe PMC",
                }
            )
            print(f"resolved {row['id']} PMID {row['pmid']}")
        else:
            print(f"unresolved {row['id']}")
    (REF / "landmark_evidence.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return resolved_hits


def slim_study(study: dict, query: str) -> dict:
    protocol = study.get("protocolSection", {})
    ident = protocol.get("identificationModule", {})
    status = protocol.get("statusModule", {})
    design = protocol.get("designModule", {})
    conditions = protocol.get("conditionsModule", {})
    arms = protocol.get("armsInterventionsModule", {})
    outcomes = protocol.get("outcomesModule", {})
    description = protocol.get("descriptionModule", {})
    interventions = []
    for item in arms.get("interventions") or []:
        interventions.append({"type": item.get("type"), "name": item.get("name")})
    measures = [item.get("measure") for item in (outcomes.get("primaryOutcomes") or []) if item.get("measure")]
    return {
        "nct_id": ident.get("nctId"),
        "title": ident.get("briefTitle"),
        "status": status.get("overallStatus"),
        "phases": design.get("phases") or [],
        "conditions": (conditions.get("conditions") or [])[:8],
        "interventions": interventions[:8],
        "primary_outcomes": measures[:3],
        "brief_summary": (description.get("briefSummary") or "")[:400],
        "source": "ClinicalTrials.gov API v2",
        "query": query,
    }


def download_trials() -> list[dict]:
    found: dict[str, dict] = {}
    for query in TRIAL_QUERIES:
        token = ""
        for _page in range(2):
            url = (
                "https://clinicaltrials.gov/api/v2/studies?query.term="
                + urllib.parse.quote(query)
                + "&pageSize=20&format=json"
            )
            if token:
                url += "&pageToken=" + urllib.parse.quote(token)
            try:
                body = fetch(url, timeout=60)
            except Exception as exc:  # noqa: BLE001
                print(f"trials query failed: {query}: {exc}")
                break
            if not isinstance(body, dict):
                break
            for study in body.get("studies") or []:
                slim = slim_study(study, query)
                if slim.get("nct_id"):
                    found.setdefault(slim["nct_id"], slim)
            token = body.get("nextPageToken") or ""
            if not token:
                break
        print(f"trials '{query}' cumulative {len(found)}")
    rows = list(found.values())
    (REAL / "clinical_trials.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return rows


def download_uniprot() -> list[dict]:
    rows = []
    for gene in GENES:
        query = f"gene_exact:{gene} AND organism_id:9606 AND reviewed:true"
        url = (
            "https://rest.uniprot.org/uniprotkb/search?query="
            + urllib.parse.quote(query)
            + "&fields=accession,gene_names,protein_name,cc_function,length&format=json&size=1"
        )
        try:
            body = fetch(url)
        except Exception as exc:  # noqa: BLE001
            print(f"uniprot {gene} failed: {exc}")
            continue
        results = body.get("results") or []
        if not results:
            print(f"uniprot {gene} empty")
            continue
        entry = results[0]
        protein = entry.get("proteinDescription", {}).get("recommendedName", {})
        full = protein.get("fullName", {}).get("value")
        function = ""
        for comment in entry.get("comments") or []:
            if comment.get("commentType") == "FUNCTION":
                texts = comment.get("texts") or []
                if texts:
                    function = (texts[0].get("value") or "")[:500]
                    break
        genes = []
        for gene_block in entry.get("genes") or []:
            name = (gene_block.get("geneName") or {}).get("value")
            if name:
                genes.append(name)
        rows.append(
            {
                "gene": gene,
                "accession": entry.get("primaryAccession"),
                "protein_name": full,
                "length": entry.get("sequence", {}).get("length"),
                "function": function,
                "gene_names": genes,
                "source": "UniProt REST",
            }
        )
        print(f"uniprot {gene} {entry.get('primaryAccession')}")
    (REAL / "uniprot.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return rows


def download_mygene() -> list[dict]:
    rows = []
    form = urllib.parse.urlencode(
        {
            "q": ",".join(GENES),
            "scopes": "symbol",
            "species": "human",
            "fields": "symbol,name,summary,entrezgene",
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        "https://mygene.info/v3/query",
        data=form,
        headers={"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            body = json.loads(response.read().decode("utf-8"))
        time.sleep(0.15)
    except Exception as exc:  # noqa: BLE001
        print(f"mygene failed: {exc}")
        body = []
    if isinstance(body, dict):
        body = body.get("hits") or body.get("results") or []
    for hit in body if isinstance(body, list) else []:
        if hit.get("notfound"):
            continue
        rows.append(
            {
                "symbol": hit.get("symbol"),
                "name": hit.get("name"),
                "entrezgene": hit.get("entrezgene"),
                "summary": (hit.get("summary") or "")[:500],
                "source": "MyGene.info",
            }
        )
    (REAL / "ncbi_gene.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(f"mygene {len(rows)}")
    return rows


def download_opentargets() -> list[dict]:
    endpoint = "https://api.platform.opentargets.org/api/v4/graphql"
    rows = []
    keywords = ("heart", "cardio", "coronary", "myocard", "atheroscl", "infarct")
    for symbol in GENES:
        try:
            search = fetch(
                endpoint,
                method="POST",
                payload={
                    "query": "query s($q:String!){search(queryString:$q, entityNames:[\"target\"], page:{index:0,size:5}){hits{id name}}}",
                    "variables": {"q": symbol},
                },
            )
        except Exception as exc:  # noqa: BLE001
            print(f"opentargets search {symbol} failed: {exc}")
            continue
        hits = (((search or {}).get("data") or {}).get("search") or {}).get("hits") or []
        ensembl = ""
        for hit in hits:
            if (hit.get("name") or "").upper() == symbol:
                ensembl = hit.get("id")
                break
        if not ensembl and hits:
            ensembl = hits[0].get("id")
        if not ensembl:
            continue
        try:
            assoc = fetch(
                endpoint,
                method="POST",
                payload={
                    "query": "query t($id:String!){target(ensemblId:$id){approvedSymbol associatedDiseases(page:{index:0,size:200}){rows{score disease{id name}}}}}",
                    "variables": {"id": ensembl},
                },
            )
        except Exception as exc:  # noqa: BLE001
            print(f"opentargets target {symbol} failed: {exc}")
            continue
        target = ((assoc or {}).get("data") or {}).get("target") or {}
        kept = []
        for row in ((target.get("associatedDiseases") or {}).get("rows") or []):
            name = ((row.get("disease") or {}).get("name") or "")
            if any(word in name.lower() for word in keywords):
                kept.append(
                    {
                        "disease_id": (row.get("disease") or {}).get("id"),
                        "disease": name,
                        "score": row.get("score"),
                    }
                )
        rows.append(
            {
                "symbol": symbol,
                "ensembl_id": ensembl,
                "associations": kept[:8],
                "source": "Open Targets Platform GraphQL",
            }
        )
        print(f"opentargets {symbol} {len(kept)} cv associations")
    (REAL / "opentargets.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return rows


def download_reactome() -> list[dict]:
    queries = [
        "Interleukin-1 signaling",
        "Interleukin-6 signaling",
        "TNF signaling",
        "Interleukin-10 signaling",
        "NLRP3 inflammasome",
        "Chemokine receptors bind chemokines",
    ]
    rows = []
    for query in queries:
        url = (
            "https://reactome.org/ContentService/search/query?query="
            + urllib.parse.quote(query)
            + "&species=Homo%20sapiens&cluster=true"
        )
        try:
            body = fetch(url)
        except Exception as exc:  # noqa: BLE001
            print(f"reactome {query} failed: {exc}")
            continue
        flat = []
        for group in (body.get("results") or []) if isinstance(body, dict) else []:
            if isinstance(group, dict) and group.get("entries"):
                flat.extend(item for item in group["entries"] if isinstance(item, dict))
            elif isinstance(group, dict):
                flat.append(group)
        top = []
        for entry in flat[:6]:
            top.append(
                {
                    "stId": entry.get("stId") or entry.get("id"),
                    "name": __import__("re").sub("<[^>]+>", "", entry.get("name") or entry.get("title") or ""),
                    "type": entry.get("type") or entry.get("exactType"),
                }
            )
        rows.append({"query": query, "hits": top, "source": "Reactome Content Service"})
        print(f"reactome {query} {len(top)}")
    (REAL / "reactome.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return rows


def download_chembl() -> list[dict]:
    drugs = [
        "canakinumab",
        "anakinra",
        "tocilizumab",
        "infliximab",
        "etanercept",
        "ziltivekimab",
        "colchicine",
        "methotrexate",
        "rilonacept",
    ]
    rows = []
    for drug in drugs:
        url = "https://www.ebi.ac.uk/chembl/api/data/molecule/search.json?q=" + urllib.parse.quote(drug) + "&limit=2"
        try:
            body = fetch(url)
        except Exception as exc:  # noqa: BLE001
            print(f"chembl {drug} failed: {exc}")
            continue
        molecules = body.get("molecules") if isinstance(body, dict) else None
        if molecules is None and isinstance(body, dict):
            molecules = body.get("molecule") or []
        for molecule in molecules or []:
            if not isinstance(molecule, dict):
                continue
            rows.append(
                {
                    "query": drug,
                    "chembl_id": molecule.get("molecule_chembl_id"),
                    "pref_name": molecule.get("pref_name"),
                    "max_phase": molecule.get("max_phase"),
                    "molecule_type": molecule.get("molecule_type"),
                    "source": "ChEMBL",
                }
            )
            break
        print(f"chembl {drug} {'hit' if molecules else 'miss'}")
    (REAL / "chembl.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return rows


def download_europepmc_context(landmarks: list[dict]) -> list[dict]:
    rows = list(landmarks)
    extra_queries = [
        "cytokine cardiovascular disease review",
        "interleukin-1 heart failure",
        "interleukin-6 atherosclerosis",
    ]
    for query in extra_queries:
        try:
            hits = europe_search(query, page_size=5)
        except Exception as exc:  # noqa: BLE001
            print(f"europepmc {query} failed: {exc}")
            continue
        for hit in hits:
            rows.append(
                {
                    "pmid": str(hit.get("pmid") or ""),
                    "doi": hit.get("doi") or "",
                    "title": hit.get("title"),
                    "year": hit.get("pubYear"),
                    "journal": hit.get("journalTitle"),
                    "query": query,
                    "source": "Europe PMC",
                }
            )
    (REAL / "europepmc.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return rows


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def main() -> None:
    REAL.mkdir(parents=True, exist_ok=True)
    errors = []
    started = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    try:
        landmarks = resolve_landmarks()
    except Exception as exc:  # noqa: BLE001
        landmarks = []
        errors.append(f"landmarks: {exc}")
    steps = [
        ("clinical_trials", download_trials),
        ("uniprot", download_uniprot),
        ("ncbi_gene", download_mygene),
        ("opentargets", download_opentargets),
        ("reactome", download_reactome),
        ("chembl", download_chembl),
    ]
    counts = {"europepmc_landmarks": len(landmarks)}
    for name, func in steps:
        try:
            rows = func()
            counts[name] = len(rows)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{name}: {exc}")
            counts[name] = 0
            print(f"FAILED {name}: {exc}")
    try:
        context = download_europepmc_context(landmarks)
        counts["europepmc"] = len(context)
    except Exception as exc:  # noqa: BLE001
        errors.append(f"europepmc: {exc}")
        counts["europepmc"] = 0
    files = {}
    for path in sorted(REAL.glob("*.json")):
        if path.name == "manifest.json":
            continue
        files[path.name] = {"bytes": path.stat().st_size, "sha256": sha256(path)}
    manifest = {
        "retrieved_at": started,
        "sources": {
            "clinical_trials": "https://clinicaltrials.gov/api/v2/studies",
            "uniprot": "https://rest.uniprot.org/",
            "ncbi_gene": "https://mygene.info/",
            "opentargets": "https://api.platform.opentargets.org/api/v4/graphql",
            "reactome": "https://reactome.org/ContentService/",
            "chembl": "https://www.ebi.ac.uk/chembl/api/data/",
            "europepmc": "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
        },
        "counts": counts,
        "files": files,
        "errors": errors,
        "notes": [
            "Registry records have no outcome label. Outcome labels stay in the curated landmark file.",
            "Abstracts are not stored. Records keep title, identifier, and a short registry summary.",
            "Upstream licenses: UniProt CC BY 4.0, Reactome CC BY 4.0, ChEMBL CC BY-SA 3.0, ClinicalTrials.gov public domain.",
        ],
    }
    (REAL / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"counts": counts, "errors": errors}, indent=2))
    if counts.get("clinical_trials", 0) < 10 or counts.get("uniprot", 0) < 8:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
