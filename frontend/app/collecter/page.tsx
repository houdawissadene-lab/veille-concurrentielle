"use client";

import Card from "@/components/Card";
import KpiCard, { KpiGrid } from "@/components/KpiCard";
import PipelineStepper from "@/components/PipelineStepper";
import RunHistoryTable from "@/components/RunHistoryTable";
import { useVeille } from "@/lib/veille-context";

export default function CollecterPage() {
  const { theme, snapshot, runHistory, isCollecting, collect } = useVeille();
  return (
    <>
      <Card>
        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "flex-start", gap: 16 }}>
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <h1>Lancer une collecte</h1>
            <span className="muted">
              Le pipeline enchaîne : exploration, extraction, nettoyage, stockage, analyses et alertes.
            </span>
          </div>
          <button type="button" className="btn-primary" onClick={collect} disabled={isCollecting}>
            {isCollecting ? "Collecte en cours…" : "Collecter maintenant"}
          </button>
        </div>

        <KpiGrid columns={4}>
          <KpiCard label="Thème actif" value={theme} size={18} />
          <KpiCard label="Pages / bruts" value={snapshot.raw_count} size={18} />
          <KpiCard label="Enregistrements extraits" value={snapshot.clean_count} size={18} />
          <KpiCard label="Rejetés" value={snapshot.rejected_count} size={18} color="#C2410C" />
        </KpiGrid>

        <PipelineStepper />

        <h2 style={{ margin: "8px 0 0", fontSize: 16 }}>Historique des exécutions</h2>
        <RunHistoryTable runs={runHistory} />
      </Card>

      <Card id="qualite">
        <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          <h2 className="title">Qualité des données</h2>
          <span className="muted">Chaque rejet garde sa raison ; on peut corriger la configuration et relancer.</span>
        </div>
        <KpiGrid columns={3}>
          <KpiCard label="Taux de validité" value={`${snapshot.validity_rate} %`} size={22} color="#15803D" />
          <KpiCard label="Doublons / filtrés" value={snapshot.rejected_count} size={22} />
          <KpiCard label="Documents valides" value={snapshot.clean_count} size={22} />
        </KpiGrid>
      </Card>
    </>
  );
}
