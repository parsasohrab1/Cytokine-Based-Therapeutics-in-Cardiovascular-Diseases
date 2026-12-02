"use client";

import { useEffect, useState } from "react";
import { api } from "../../lib/api";

type Dash = {
  protocol_count: number;
  by_band: Record<string, number>;
  by_gene: { gene: string; count: number }[];
  mean_feasibility: number;
  mean_fit: number;
  high_translational_risk: number;
};

export default function DashboardPage() {
  const [body, setBody] = useState<Dash | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Dash>("/api/v1/dashboard").then(setBody).catch((exc: Error) => setError(exc.message));
  }, []);
  if (error) return <p className="error">{error}</p>;
  if (!body) return <p>Loading the editor view…</p>;
  return (
    <>
      <h1>Editor dashboard</h1>
      <section className="grid">
        <article className="card"><div className="num">{body.protocol_count}</div><div className="muted">Protocols</div></article>
        <article className="card"><div className="num">{body.high_translational_risk}</div><div className="muted">Low-feasibility, higher translational risk</div></article>
        <article className="card"><div className="num">{body.mean_fit}</div><div className="muted">Mean special-issue fit</div></article>
      </section>
      <section className="grid">
        <article className="panel">
          <h2>Feasibility bands</h2>
          {Object.entries(body.by_band).map(([band, count]) => (
            <p key={band}><span className={`band ${band}`}>{band}</span> {count}</p>
          ))}
        </article>
        <article className="panel">
          <h2>Mechanisms</h2>
          <ul className="clean">{body.by_gene.slice(0, 8).map((row) => <li key={row.gene}>{row.gene}: {row.count}</li>)}</ul>
        </article>
        <article className="panel">
          <h2>Reading the board</h2>
          <p>Mean feasibility is {body.mean_feasibility}. Low band means the curated human evidence is missing, neutral, or harmful for that setting.</p>
        </article>
      </section>
    </>
  );
}
