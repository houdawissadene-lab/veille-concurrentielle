"use client";

import { useVeille } from "@/lib/veille-context";

/** Suivi des 6 étapes du pipeline sur l'écran Collecter. */
export default function PipelineStepper() {
  const { snapshot, isCollecting, sourcesInfo, lastCollect } = useVeille();
  const sources = lastCollect?.sources ?? sourcesInfo?.sources ?? [];
  const steps = [
    { title: "Exploration", sub: `${sources.length} source(s)` },
    { title: "Extraction", sub: `${snapshot.raw_count} bruts` },
    { title: "Nettoyage", sub: `${snapshot.clean_count} valides` },
    { title: "Stockage", sub: "OK" },
    { title: "Analyses", sub: `${Object.keys(snapshot.trends).length} mots-clés` },
    { title: "Alertes", sub: "Prêt" },
  ];
  const done = snapshot.clean_count > 0 && !isCollecting;

  return (
    <div style={{ border: "1px solid #E7E3DA", borderRadius: 10, padding: 16, display: "flex", flexDirection: "column", gap: 12 }}>
      <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8, fontSize: 13 }}>
        <span style={{ fontWeight: 600 }}>
          {isCollecting ? "Collecte en cours" : snapshot.clean_count > 0 ? "Pipeline prêt / terminé" : "En attente de collecte"}
        </span>
        <span style={{ color: "#5E5870" }}>Sources : {sources.map((s) => s.name).join(", ") || "—"}</span>
      </div>
      <ol style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gridTemplateColumns: "repeat(6, minmax(0, 1fr))", gap: 8 }}>
        {steps.map((st, idx) => {
          const running = isCollecting && idx === 1;
          return (
            <li key={st.title} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 6, textAlign: "center" }}>
              <span
                style={{
                  width: 28, height: 28, borderRadius: 999,
                  background: done ? "#16A34A" : running ? "#5B3FD6" : "transparent",
                  border: !done && !running ? "1px solid #CBD5E1" : "none",
                  color: done || running ? "#FFFFFF" : "#64748B",
                  display: "inline-flex", alignItems: "center", justifyContent: "center", fontSize: 13,
                }}
              >
                {done ? "✓" : idx + 1}
              </span>
              <span style={{ fontSize: 13, fontWeight: 600, color: "#1F1B2E" }}>{st.title}</span>
              <span style={{ fontSize: 11, color: "#64748B" }}>{st.sub}</span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
