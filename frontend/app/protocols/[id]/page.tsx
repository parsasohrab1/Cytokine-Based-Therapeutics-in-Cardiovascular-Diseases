"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { API, api } from "../../../lib/api";

type Detail = {
  id: string;
  orcid: string;
  version: number;
  protocol: Record<string, string | number | boolean>;
  score?: {
    feasibility_detail?: { band: string; feasibility: number; explanation: string; reasons: string[]; retrieved_trials: { id: string; outcome: string; pmid?: string }[] };
    fit_detail?: { fit: number; fit_band: string; parts: Record<string, number> };
  };
};

export default function ProtocolPage() {
  const params = useParams<{ id: string }>();
  const [body, setBody] = useState<Detail | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!params.id) return;
    api<Detail>(`/api/v1/protocols/${params.id}`).then(setBody).catch((exc: Error) => setError(exc.message));
  }, [params.id]);
  if (error) return <p className="error">{error}</p>;
  if (!body) return <p>Loading the protocol…</p>;
  const fit = body.score?.fit_detail;
  const feas = body.score?.feasibility_detail;
  return (
    <>
      <p className="muted">{body.id} · version {body.version} · ORCID {body.orcid}</p>
      <h1>{String(body.protocol.title)}</h1>
      <div className="row">
        <span className={`band ${feas?.band}`}>{feas?.band} feasibility {feas?.feasibility}</span>
        <span className={`band ${fit?.fit_band}`}>{fit?.fit_band} fit {fit?.fit}</span>
        <a className="button ghost" href={`${API}/api/v1/protocols/${body.id}/export`}>Export citation JSON</a>
      </div>
      <section className="grid">
        <article className="panel"><h2>Chain</h2><p>{String(body.protocol.gene)} · {String(body.protocol.population)} · {String(body.protocol.biomarker)} · {String(body.protocol.primary_endpoint)}</p><p>{String(body.protocol.mechanism_summary)}</p></article>
        <article className="panel"><h2>Why this score</h2><ul className="clean">{feas?.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul></article>
        <article className="panel"><h2>Fit parts</h2><ul className="clean">{Object.entries(fit?.parts || {}).map(([key, value]) => <li key={key}>{key}: {value}/25</li>)}</ul></article>
      </section>
      <h2>Retrieved trials</h2>
      <table>
        <tbody>
          {feas?.retrieved_trials.map((trial) => <tr key={trial.id}><td>{trial.id}</td><td>{trial.outcome}</td><td>{trial.pmid}</td></tr>)}
        </tbody>
      </table>
    </>
  );
}
