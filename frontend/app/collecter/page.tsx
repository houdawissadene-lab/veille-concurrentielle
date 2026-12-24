"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import Card from "@/components/Card";
import KpiCard, { KpiGrid } from "@/components/KpiCard";
import Notice from "@/components/Notice";
import PipelineStepper from "@/components/PipelineStepper";
import RunHistoryTable from "@/components/RunHistoryTable";
import RunLog from "@/components/RunLog";
import { useVeille } from "@/lib/veille-context";

export default function CollecterPage() {
  const { theme, snapshot, runHistory, isCollecting, collect, lastCollect, sourcesInfo, lockOf, projectId, domains } = useVeille();
  const [openLog, setOpenLog] = useState<string | null>(null);
  useEffect(() => setOpenLog(null), [projectId]);
  // Après une relance, on montre le journal de la nouvelle collecte et ses différences.
  const latest = runHistory[0];
  useEffect(() => {
    if (latest?.replay_of) setOpenLog((open) => (open === latest.replay_of ? latest.id : open));
  }, [latest]);
  const sources: { name: string; url: string; type: string; read?: number; documents?: number; error?: string }[] =
    lastCollect?.sources ?? sourcesInfo?.sources ?? [];
  const emptySources = lastCollect?.sources.filter((s) => s.read === 0 && !s.error).length ?? 0;

  const gdeltError = lastCollect?.sources.find((s) => s.type === "gdelt" && s.error)?.error;
  const gdeltUsed = lastCollect?.sources.some((s) => s.type === "gdelt") ?? false;
  const googleUsed = lastCollect?.sources.some((s) => s.name.startsWith("Google News")) ?? false;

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
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            <button type="button" className="btn-primary" onClick={collect} disabled={isCollecting}>
              {isCollecting ? "Collecte en cours…" : "Collecter maintenant"}
            </button>
            {!isCollecting && !lockOf(4) && <Link href="/analyser" className="btn-primary">Voir l&apos;analyse →</Link>}
          </div>
        </div>

        <KpiGrid columns={4}>
          <KpiCard label="Thème actif" value={theme} size={18} />
          <KpiCard label="Pages / bruts" value={snapshot.raw_count} size={18} />
          <KpiCard label="Documents affichés" value={snapshot.clean_count} size={18} />
          <KpiCard label="Doublons" value={snapshot.rejected_count} size={18} color="#C2410C" />
        </KpiGrid>

        {snapshot.hidden_count > 0 && (
          <Notice>
            {snapshot.hidden_count} document(s) déjà collectés ne citent ni vos mots-clés ni vos concurrents actuels, ou ont été trouvés deux fois : ils
            sont conservés, mais pas affichés ni analysés.
          </Notice>
        )}
        {lastCollect && lastCollect.keyword_matches === 0 && (
          <Notice>
            Aucun document collecté ne contient vos mots-clés ({lastCollect.keywords.join(", ")}). Les sources
            interrogées ne parlent peut-être pas de ce sujet : voir la liste ci-dessous.
          </Notice>
        )}
        {lastCollect && lastCollect.ignored_settings.length > 0 && (
          <Notice>
            Réglages ignorés lors de cette collecte : {lastCollect.ignored_settings.join(", ")}.
          </Notice>
        )}

        {gdeltUsed && googleUsed && !domains.length && (
          <Notice>
            {gdeltError ?? "GDELT a renvoyé trop peu d'articles pour une analyse"} : Google News a pris le relais pour cette
            collecte. Vous pouvez relancer une collecte plus tard pour réessayer GDELT.
          </Notice>
        )}

        <PipelineStepper />

        <h2 style={{ margin: "8px 0 0", fontSize: 16 }}>
          {lastCollect ? "Sources interrogées" : "Sources déclarées dans le projet"}
        </h2>
        {!lastCollect && (
          <span className="muted">
            Les recherches et les URLs choisies dans Configurer s&apos;y ajoutent au moment de la collecte. Les fichiers
            d&apos;exemple (data/) ne servent que si aucune source web n&apos;est choisie.
          </span>
        )}
        {sources.length > 0 ? (
          <table className="t">
            <thead>
              <tr>
                <th scope="col">Nom</th>
                <th scope="col">Type</th>
                <th scope="col">Adresse</th>
                {lastCollect && <th scope="col">Documents gardés</th>}
              </tr>
            </thead>
            <tbody>
              {sources.map((s) => (
                <tr key={`${s.name}-${s.url}`}>
                  <td>{s.name}</td>
                  <td>{s.type}</td>
                  <td style={{ wordBreak: "break-all", fontSize: 12 }}>{s.url}</td>
                  {"documents" in s && <td>{s.error ? "Pas de réponse" : s.read === s.documents ? s.documents : `${s.documents} sur ${s.read}`}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <Notice>{lastCollect ? "Aucune source à interroger avec ces réglages." : "Aucune source à afficher."}</Notice>
        )}
        {lastCollect?.sources.some((s) => s.type === "media") && (
          <span className="muted">
            GDELT et les flux de médias : seuls les articles dont le titre ou le résumé cite vos mots-clés ou vos
            concurrents sont gardés.
          </span>
        )}
        {gdeltUsed && (
          <span className="muted">
            Recherche d&apos;articles : <a href="https://www.gdeltproject.org/" target="_blank" rel="noreferrer">The GDELT Project</a>.
          </span>
        )}
        {emptySources > 0 && (
          <Notice>
            {emptySources} source(s) sans document : soit la recherche ne donne rien, soit le site est injoignable ou
            refuse la collecte. Le détail est dans le terminal de l&apos;API.
          </Notice>
        )}

        <h2 style={{ margin: "8px 0 0", fontSize: 16 }}>Historique des exécutions</h2>
        <RunHistoryTable runs={runHistory} onOpenLog={setOpenLog} />
        {openLog && <RunLog runId={openLog} onClose={() => setOpenLog(null)} />}
      </Card>

      <Card id="qualite">
        <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          <h2 className="title">Qualité des données</h2>
          <span className="muted">Toutes les collectes de ce projet, doublons enlevés.</span>
        </div>
        <KpiGrid columns={3}>
          <KpiCard label="Taux de validité" value={snapshot.raw_count ? `${snapshot.validity_rate} %` : "—"} size={22} color="#15803D" />
          <KpiCard label="Doublons" value={snapshot.rejected_count} size={22} />
          <KpiCard label="Documents valides" value={snapshot.raw_count - snapshot.rejected_count} size={22} />
        </KpiGrid>
      </Card>
    </>
  );
}
