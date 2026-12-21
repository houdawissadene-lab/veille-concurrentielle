"use client";

import Card from "@/components/Card";
import { useFilteredDocs, useVeille } from "@/lib/veille-context";

export default function AnalyserPage() {
  const { snapshot } = useVeille();
  const docs = useFilteredDocs();
  return (
    <Card>
      <h1>Analyser — Tendances & Documents</h1>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
        {Object.entries(snapshot.trends).map(([kw, count]) => (
          <span key={kw} style={{ background: "#F1EEFC", color: "#3A2399", padding: "6px 12px", borderRadius: 999, fontSize: 13, fontWeight: 600 }}>
            {kw} : {count}
          </span>
        ))}
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        {docs.map((d) => (
          <div key={d.url || d.title} className="kpi">
            <div style={{ fontWeight: 700 }}>
              {d.title} <span style={{ fontWeight: 400, color: "#5E5870", fontSize: 13 }}>({d.source})</span>
            </div>
            <div style={{ fontSize: 12, color: "#4C2FC0", marginTop: 2 }}>{d.url}</div>
            {d.keywords.length > 0 && (
              <div style={{ fontSize: 12, color: "#5E5870", marginTop: 4 }}>Mots-clés : {d.keywords.join(", ")}</div>
            )}
            <p style={{ fontSize: 13, marginTop: 8 }}>{d.content}</p>
          </div>
        ))}
      </div>
    </Card>
  );
}
