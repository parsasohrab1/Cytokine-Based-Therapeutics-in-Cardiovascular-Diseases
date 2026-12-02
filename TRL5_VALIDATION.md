# TRL 5 record — CardioCytokineTx

## Claim

The integrated software subsystem is exercised in a relevant research-data environment: public trial registry records, protein and pathway records, target-disease associations, and a curated set of published cardiovascular outcomes. A user can map a cytokine, pre-register a protocol, receive an explained score, and an editor can read the dashboard.

## What was held fixed before scoring

`data/evaluation/protocols.json` states the expected band and the clinical reason for each case. Expected bands follow one policy:

- **High** only when a compatible positive hard-outcome trial exists for that drug, or for the same inhibitory modality on the same gene.
- **Moderate** when the human evidence is a surrogate, a related population, or an indirect drug such as colchicine for a selective NLRP3 inhibitor.
- **Low** when the curated evidence shows harm or futility, or the protocol is a phase-3 event study without a human bridge.

The engine does not read `expected_band`. Leave-one-out hides the named landmark and rescores. A drop is a successful sensitivity result, not a failure.

## Gates

| Gate | Threshold |
| --- | --- |
| Landmark band accuracy | ≥ 0.80 |
| Novel band accuracy | ≥ 0.75 |
| Registry trials | ≥ 25 |
| UniProt proteins | ≥ 8 |
| Landmarks with a resolved PMID | ≥ 7 |
| Synthetic protocols / mechanistic studies | ≥ 100 / ≥ 150 |
| Real source files | ≥ 4 |
| Synthetic records use more than one feasibility band | required |
| IL-1β map returns CANTOS and at least one registry hit | required |

On the committed snapshot the gates pass. Landmark accuracy is 1.00 (10/10). Novel accuracy is 1.00 (14/14). The disk holds 307 ClinicalTrials.gov records, 14 reviewed UniProt proteins, 14 Open Targets gene cards, and 9 landmark PMIDs resolved from Europe PMC. Hiding CANTOS moves that protocol from 82 (high) to 56 (moderate). Hiding ATTACH leaves infliximab in HFrEF in the low band (1, then 19). The booleans and the full leave-one-out table are in `data/validation/trl5_report.json`, written by:

```bash
python scripts/validate_trl5.py
```

## Not claimed

This is not a medical device, not a substitute for a protocol review board, and not evidence that a future molecule will succeed. Synthetic `rubric_band` values are an independent labeling function for the generated corpus. Agreement with the engine, if reported, is a consistency check only.
