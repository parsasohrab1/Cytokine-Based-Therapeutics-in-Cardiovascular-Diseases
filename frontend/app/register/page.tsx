"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";

type Choice = { id: string; label: string };
type Gene = { symbol: string; name: string };
type Options = {
  genes: Gene[];
  populations: Choice[];
  modalities: Choice[];
  actions: Choice[];
  models: Choice[];
  endpoint_classes: Choice[];
  biomarkers: string[];
};

const EMPTY = {
  title: "IL-6 ligand antibody for residual inflammatory risk after prior MI",
  gene: "IL6",
  drug_name: "new-il6-mab",
  modality: "antibody",
  action: "inhibit",
  indication: "Prior myocardial infarction with elevated hs-CRP",
  population: "prior_mi",
  preclinical_model: "pig",
  biomarker: "hs-CRP",
  biomarker_enriched: true,
  primary_endpoint: "MACE",
  endpoint_class: "hard_cv",
  phase: 3,
  sample_size: 7000,
  mechanism_summary:
    "IL-6 signaling downstream of IL-1β induces hepatic CRP. This protocol asks whether ligand blockade, enriched on hs-CRP, changes hard cardiovascular events.",
  inclusion_criteria: "Prior MI and hs-CRP at least 2 mg/L",
  exclusion_criteria: "Active infection",
  orcid: "9000-0000-0000-0018",
  consent_research: true,
  investigator_name: "",
};

export default function RegisterPage() {
  const [options, setOptions] = useState<Options | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [result, setResult] = useState<{ id: string; score: { feasibility_detail: { band: string; feasibility: number; explanation: string } } } | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Options>("/api/v1/options").then(setOptions).catch((exc: Error) => setError(exc.message));
  }, []);

  function set<K extends keyof typeof form>(key: K, value: (typeof form)[K]) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    try {
      const created = await api<typeof result>("/api/v1/protocols", { method: "POST", body: JSON.stringify(form) });
      setResult(created);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Could not register");
    }
  }

  return (
    <>
      <h1>Translational protocol pre-registration</h1>
      <p className="lede">The stored object is the protocol, not the manuscript. A valid ORCID checksum is the author key. Consent covers storage of that identifier.</p>
      <form className="form panel" onSubmit={submit}>
        <label className="wide">Title<input value={form.title} onChange={(event) => set("title", event.target.value)} /></label>
        <label>Gene
          <select value={form.gene} onChange={(event) => set("gene", event.target.value)}>
            {options?.genes.map((gene) => <option key={gene.symbol} value={gene.symbol}>{gene.symbol}</option>)}
          </select>
        </label>
        <label>Drug or modality name<input value={form.drug_name} onChange={(event) => set("drug_name", event.target.value)} /></label>
        <label>Modality
          <select value={form.modality} onChange={(event) => set("modality", event.target.value)}>
            {options?.modalities.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
          </select>
        </label>
        <label>Action
          <select value={form.action} onChange={(event) => set("action", event.target.value)}>
            {options?.actions.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
          </select>
        </label>
        <label>Population
          <select value={form.population} onChange={(event) => set("population", event.target.value)}>
            {options?.populations.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
          </select>
        </label>
        <label>Preclinical model
          <select value={form.preclinical_model} onChange={(event) => set("preclinical_model", event.target.value)}>
            {options?.models.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
          </select>
        </label>
        <label>Biomarker
          <select value={form.biomarker} onChange={(event) => set("biomarker", event.target.value)}>
            {options?.biomarkers.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
        </label>
        <label>Endpoint class
          <select value={form.endpoint_class} onChange={(event) => set("endpoint_class", event.target.value)}>
            {options?.endpoint_classes.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
          </select>
        </label>
        <label className="wide">Indication<input value={form.indication} onChange={(event) => set("indication", event.target.value)} /></label>
        <label className="wide">Primary endpoint<input value={form.primary_endpoint} onChange={(event) => set("primary_endpoint", event.target.value)} /></label>
        <label>Phase<input type="number" min={1} max={4} value={form.phase} onChange={(event) => set("phase", Number(event.target.value))} /></label>
        <label>Sample size<input type="number" value={form.sample_size} onChange={(event) => set("sample_size", Number(event.target.value))} /></label>
        <label className="wide">Mechanism<textarea value={form.mechanism_summary} onChange={(event) => set("mechanism_summary", event.target.value)} /></label>
        <label>ORCID<input value={form.orcid} onChange={(event) => set("orcid", event.target.value)} /></label>
        <label>Investigator name (optional)<input value={form.investigator_name} onChange={(event) => set("investigator_name", event.target.value)} /></label>
        <label className="wide">
          <span><input type="checkbox" checked={form.biomarker_enriched} onChange={(event) => set("biomarker_enriched", event.target.checked)} /> Enrich enrollment on the biomarker</span>
        </label>
        <label className="wide">
          <span><input type="checkbox" checked={form.consent_research} onChange={(event) => set("consent_research", event.target.checked)} /> I consent to storage of this pre-registration and the ORCID iD.</span>
        </label>
        <div className="wide row">
          <button type="submit">Register and score</button>
          <button type="button" className="ghost" onClick={() => set("orcid", "9000-0000-0000-0018")}>Use demo ORCID</button>
        </div>
      </form>
      {error && <p className="error">{error}</p>}
      {result && (
        <article className="panel">
          <h2>Registered {result.id}</h2>
          <p><span className={`band ${result.score.feasibility_detail.band}`}>{result.score.feasibility_detail.band}</span> {result.score.feasibility_detail.feasibility}/100</p>
          <p>{result.score.feasibility_detail.explanation}</p>
          <Link href={`/protocols/${result.id}`}>Open the record</Link>
        </article>
      )}
    </>
  );
}
