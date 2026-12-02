"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "../lib/api";

type Health = { counts: Record<string, number>; database: string; redis: boolean };
type Dash = { protocol_count: number; mean_feasibility: number; mean_fit: number; by_band: Record<string, number> };

export default function HomePage() {
  const [health, setHealth] = useState<Health | null>(null);
  const [dash, setDash] = useState<Dash | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api<Health>("/health"), api<Dash>("/api/v1/dashboard")])
      .then(([left, right]) => {
        setHealth(left);
        setDash(right);
      })
      .catch((exc: Error) => setError(exc.message));
  }, []);

  return (
    <>
      <p className="muted">Cytokine-based therapeutics in cardiovascular disease</p>
      <h1>Register the path from cytokine to clinic before the paper exists.</h1>
      <p className="lede">
        CardioCytokineTx stores a translational protocol — mechanism, preclinical model, biomarker, and clinical endpoint —
        then scores whether public trial evidence supports that path. The number is an explainable evidence policy.
        It is research decision support, not a treatment recommendation.
      </p>
      {error && <p className="error">API unavailable. Start the backend on port 8000. {error}</p>}
      <section className="grid">
        <article className="card">
          <div className="num">{health?.counts.registry_trials ?? "–"}</div>
          <div className="muted">ClinicalTrials.gov records on disk</div>
        </article>
        <article className="card">
          <div className="num">{health?.counts.landmarks ?? "–"}</div>
          <div className="muted">Curated outcome trials</div>
        </article>
        <article className="card">
          <div className="num">{dash?.protocol_count ?? "–"}</div>
          <div className="muted">Protocols in this workspace</div>
        </article>
      </section>
      <section className="grid">
        <article className="panel">
          <h2>1. Map</h2>
          <p>Follow a cytokine through its biomarker bridge, curated trials, registry hits, and protein record.</p>
        </article>
        <article className="panel">
          <h2>2. Pre-register</h2>
          <p>File the protocol under an ORCID checksum. The first version stays addressable. Later edits become new versions.</p>
        </article>
        <article className="panel">
          <h2>3. Score</h2>
          <p>Feasibility uses published outcomes. Fit measures the special-issue chain from mechanism to clinical application.</p>
        </article>
      </section>
      <div className="row">
        <Link className="button" href="/register">Pre-register a protocol</Link>
        <Link className="button ghost" href="/map">Open the mapper</Link>
      </div>
      {dash && (
        <p className="muted">
          Mean feasibility {dash.mean_feasibility} · mean fit {dash.mean_fit} · database {health?.database} · redis {health?.redis ? "on" : "off"}
        </p>
      )}
    </>
  );
}
