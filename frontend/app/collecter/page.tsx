"use client";

import Card from "@/components/Card";
import KpiCard, { KpiGrid } from "@/components/KpiCard";
import Notice from "@/components/Notice";
import PipelineStepper from "@/components/PipelineStepper";
import RunHistoryTable from "@/components/RunHistoryTable";
import { useVeille } from "@/lib/veille-context";

export default function CollecterPage() {
  const { theme, snapshot, runHistory, isCollecting, collect, lastCollect, sourcesInfo } = useVeille();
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

        {lastCollect && lastCollect.keyword_matches === 0 && (
          <Notice>
            Aucun document collecté ne contient vos mots-clés ({lastCollect.keywords.join(", ")}). Les sources
            interrogées ne parlent peut-être pas de ce sujet : voir la liste ci-dessous.
          </Notice>
        )}
        {lastCollect && lastCollect.ignored_settings.length > 0 && (
          <Notice>
            Réglages ignorés par le pipeline lors de cette collecte : {lastCollect.ignored_settings.join(", ")}.
          </Notice>
        )}

        <PipelineStepper />

        <h2 style={{ margin: "8px 0 0", fontSize: 16 }}>Sources interrogées</h2>
        {sourcesInfo && sourcesInfo.sources.length > 0 ? (
          <table className="t">
            <thead>
              <tr>
                <th scope="col">Nom</th>
                <th scope="col">Type</th>
                <th scope="col">Adresse</th>
              </tr>
            </thead>
            <tbody>
              {sourcesInfo.sources.map((s) => (
                <tr key={`${s.name}-${s.url}`}>
                  <td>{s.name}</td>
                  <td>{s.type}</td>
                  <td style={{ wordBreak: "break-all", fontSize: 12 }}>{s.url}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <Notice>
            {sourcesInfo ? "Aucune source déclarée dans data/samples/sources.json." : "Liste des sources indisponible."}
          </Notice>
        )}
        {sourcesInfo?.sources.some((s) => s.url.startsWith("data/")) && (
          <span className="muted">
            Les sources dont l&apos;adresse commence par data/ sont des fichiers d&apos;exemple fictifs.
          </span>
        )}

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
