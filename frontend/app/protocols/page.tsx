"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";

type Item = {
  id: string;
  origin: string;
  protocol: { title: string; gene: string };
  score?: { feasibility_detail?: { band?: string; feasibility?: number }; fit_detail?: { fit?: number } };
};

export default function ProtocolsPage() {
  const [items, setItems] = useState<Item[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    api<{ items: Item[] }>("/api/v1/protocols").then((data) => setItems(data.items)).catch((exc: Error) => setError(exc.message));
  }, []);
  return (
    <>
      <h1>Registered protocols</h1>
      {error && <p className="error">{error}</p>}
      <table>
        <thead><tr><th>ID</th><th>Gene</th><th>Title</th><th>Feasibility</th><th>Fit</th><th>Origin</th></tr></thead>
        <tbody>
          {items.slice(0, 80).map((item) => (
            <tr key={item.id}>
              <td><Link href={`/protocols/${item.id}`}>{item.id}</Link></td>
              <td>{item.protocol.gene}</td>
              <td>{item.protocol.title}</td>
              <td><span className={`band ${item.score?.feasibility_detail?.band}`}>{item.score?.feasibility_detail?.band}</span> {item.score?.feasibility_detail?.feasibility}</td>
              <td>{item.score?.fit_detail?.fit}</td>
              <td>{item.origin}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
