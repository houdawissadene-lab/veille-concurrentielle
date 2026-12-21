"use client";

import Card from "@/components/Card";
import KpiCard, { KpiGrid } from "@/components/KpiCard";
import { useVeille } from "@/lib/veille-context";

export default function ProjetsPage() {
  const { project, goal, theme, snapshot, runHistory } = useVeille();
  return (
    <Card>
      <h1>Projets — {project}</h1>
      <p className="muted" style={{ fontSize: 14 }}>
        <strong>Objectif :</strong> {goal} · <strong>Thème :</strong> {theme}
      </p>
      <KpiGrid columns={3}>
        <KpiCard label="Documents bruts" value={snapshot.raw_count} />
        <KpiCard label="Documents valides" value={snapshot.clean_count} />
        <KpiCard label="Exécutions" value={runHistory.length} />
      </KpiGrid>
    </Card>
  );
}
