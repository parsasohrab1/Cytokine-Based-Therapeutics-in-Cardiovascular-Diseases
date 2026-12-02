"use client";

import { useEffect, useState } from "react";
import { api } from "../../lib/api";

type Landmark = { id: string; pmid?: string; title: string; outcome: string; population: string; drugs: string[] };
type Trial = { nct_id: string; title: string; status?: string; phases?: string[] };

export default function EvidencePage() {
  const [landmarks, setLandmarks] = useState<Landmark[]>([]);
  const [trials, setTrials] = useState<Trial[]>([]);
  const [gene, setGene] = useState("IL6");
  const [error, setError] = useState("");

  useEffect(() => {
    api<{ items: Landmark[] }>("/api/v1/evidence/landmarks").then((data) => setLandmarks(data.items)).catch((exc: Error) => setError(exc.message));
  }, []);

  function load(next = gene) {
    api<{ items: Trial[] }>(`/api/v1/evidence/trials?gene=${encodeURIComponent(next)}&limit=20`)
      .then((data) => setTrials(data.items))
      .catch((exc: Error) => setError(exc.message));
  }

  useEffect(() => { load("IL6"); }, []);

  return (
    <>
      <h1>Evidence locker</h1>
      <p className="lede">Outcome labels are curated from the papers. Registry rows are downloaded and unlabeled.</p>
      {error && <p className="error">{error}</p>}
      <table>
        <thead><tr><th>Trial</th><th>Outcome</th><th>Population</th><th>PMID</th><th>Title</th></tr></thead>
        <tbody>
          {landmarks.map((row) => (
            <tr key={row.id}><td>{row.id}</td><td>{row.outcome}</td><td>{row.population}</td><td>{row.pmid}</td><td>{row.title}</td></tr>
          ))}
        </tbody>
      </table>
      <div className="row" style={{ marginTop: 18 }}>
        <label>Registry filter<input value={gene} onChange={(event) => setGene(event.target.value)} /></label>
        <button onClick={() => load()}>Filter</button>
      </div>
      <table>
        <tbody>
          {trials.map((trial) => <tr key={trial.nct_id}><td>{trial.nct_id}</td><td>{trial.status}</td><td>{(trial.phases || []).join(", ")}</td><td>{trial.title}</td></tr>)}
        </tbody>
      </table>
    </>
  );
}
