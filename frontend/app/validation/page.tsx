"use client";

import { useEffect, useState } from "react";
import { api } from "../../lib/api";

type Report = {
  status?: string;
  passed?: boolean;
  claim?: string;
  not_claimed?: string;
  checks?: Record<string, boolean>;
  splits?: Record<string, { n: number; accuracy: number; misses: string[] }>;
  leave_one_out?: { id: string; full_band: string; loo_band: string; full_score: number; loo_score: number; hidden: string[] }[];
};

export default function ValidationPage() {
  const [body, setBody] = useState<Report | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Report>("/api/v1/validation").then(setBody).catch((exc: Error) => setError(exc.message));
  }, []);
  if (error) return <p className="error">{error}</p>;
  if (!body) return <p>Loading the validation record…</p>;
  if (body.status === "not_generated") return <p>Run <code>python scripts/validate_trl5.py</code> to write the report.</p>;
  return (
    <>
      <h1>Technology readiness</h1>
      <p className="lede">{body.claim}</p>
      <p className={`band ${body.passed ? "high" : "low"}`}>{body.passed ? "Gates passed" : "Gates not passed"}</p>
      <p>{body.not_claimed}</p>
      <section className="grid">
        {Object.entries(body.checks || {}).map(([name, ok]) => (
          <article className="card" key={name}><strong>{ok ? "Pass" : "Fail"}</strong><div className="muted">{name}</div></article>
        ))}
      </section>
      <h2>Band accuracy</h2>
      <ul className="clean">
        {Object.entries(body.splits || {}).map(([name, split]) => (
          <li key={name}>{name}: {split.accuracy} on {split.n}{split.misses.length ? ` · misses ${split.misses.join(", ")}` : ""}</li>
        ))}
      </ul>
      <h2>Leave-one-trial-out</h2>
      <table>
        <tbody>
          {(body.leave_one_out || []).map((row) => (
            <tr key={row.id}><td>{row.id}</td><td>hide {row.hidden.join(", ")}</td><td>{row.full_score} {row.full_band}</td><td>{row.loo_score} {row.loo_band}</td></tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
