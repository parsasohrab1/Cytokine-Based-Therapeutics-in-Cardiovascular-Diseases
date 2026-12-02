"use client";

import { useEffect, useState } from "react";
import { api } from "../../lib/api";

type Gene = { symbol: string; name: string };
type MapBody = {
  card: { name: string; note: string };
  chain: { step: string; label: string; detail?: string }[];
  bridge: { support?: string; citation?: string; note?: string } | null;
  uniprot: { accession?: string; protein_name?: string; function?: string } | null;
  curated_trials: { id: string; outcome: string; title: string; pmid?: string }[];
  registry_trials: { nct_id: string; title: string; status?: string }[];
  opentargets: { associations?: { disease: string; score: number }[] }[];
};

export default function MapPage() {
  const [genes, setGenes] = useState<Gene[]>([]);
  const [symbol, setSymbol] = useState("IL1B");
  const [body, setBody] = useState<MapBody | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<{ genes: Gene[] }>("/api/v1/options").then((data) => setGenes(data.genes)).catch((exc: Error) => setError(exc.message));
  }, []);

  function load(next = symbol) {
    setError("");
    api<MapBody>(`/api/v1/map/${next}`).then(setBody).catch((exc: Error) => setError(exc.message));
  }

  useEffect(() => {
    load("IL1B");
  }, []);

  return (
    <>
      <h1>Mechanistic-to-clinical map</h1>
      <div className="row">
        <label>
          Cytokine
          <select value={symbol} onChange={(event) => setSymbol(event.target.value)}>
            {genes.map((gene) => (
              <option key={gene.symbol} value={gene.symbol}>{gene.symbol} — {gene.name}</option>
            ))}
          </select>
        </label>
        <button onClick={() => load()}>Map</button>
      </div>
      {error && <p className="error">{error}</p>}
      {body && (
        <>
          <div className="chain">
            {body.chain.map((step) => (
              <span key={step.step}><strong>{step.step}</strong><br />{step.label}</span>
            ))}
          </div>
          <section className="grid">
            <article className="panel">
              <h2>{body.card.name}</h2>
              <p>{body.card.note}</p>
              {body.uniprot && <p className="muted">UniProt {body.uniprot.accession}. {body.uniprot.function}</p>}
            </article>
            <article className="panel">
              <h2>Bridge</h2>
              <p>{body.bridge?.note || "No curated bridge."}</p>
              <p className="muted">{body.bridge?.support} · {body.bridge?.citation}</p>
            </article>
            <article className="panel">
              <h2>Open Targets</h2>
              <ul className="clean">
                {(body.opentargets[0]?.associations || []).slice(0, 5).map((row) => (
                  <li key={row.disease}>{row.disease} ({row.score?.toFixed?.(2) ?? row.score})</li>
                ))}
              </ul>
            </article>
          </section>
          <h2>Curated outcomes</h2>
          <table>
            <tbody>
              {body.curated_trials.map((trial) => (
                <tr key={trial.id}><td>{trial.id}</td><td className={`band ${trial.outcome === "positive" ? "high" : trial.outcome === "harm" ? "low" : "moderate"}`}>{trial.outcome}</td><td>{trial.title}</td><td>{trial.pmid}</td></tr>
              ))}
            </tbody>
          </table>
          <h2>Registry hits</h2>
          <table>
            <tbody>
              {body.registry_trials.map((trial) => (
                <tr key={trial.nct_id}><td>{trial.nct_id}</td><td>{trial.status}</td><td>{trial.title}</td></tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </>
  );
}
