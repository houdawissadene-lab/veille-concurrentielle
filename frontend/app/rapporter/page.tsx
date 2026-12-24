"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import AlertBadge from "@/components/AlertBadge";
import Card from "@/components/Card";
import Notice from "@/components/Notice";
import ReportCard from "@/components/ReportCard";
import { csvExportUrl, pdfExportUrl } from "@/lib/api";
import type { AlertLevel } from "@/lib/types";
import { useFilteredDocs, useVeille } from "@/lib/veille-context";

const LEVELS: { id: AlertLevel; label: string; help: string }[] = [
  { id: "baisse", label: "Baisse", help: "mentions en baisse au-delà du seuil" },
  { id: "variation", label: "Variation anormale", help: "hausse au-delà du seuil" },
  { id: "opportunite", label: "Opportunité", help: "mot-clé qui apparaît cette semaine" },
];

export default function RapporterPage() {
  const {
    alertsWeek,
    project, projectId, dataSource, setDataSource, alertThreshold, setAlertThreshold, alertLevels, toggleAlertLevel,
    alerts, alertsError, markAlertsRead, snapshot,
  } = useVeille();
  const docs = useFilteredDocs();
  const [thresholdInput, setThresholdInput] = useState(String(alertThreshold));
  const [csvSource, setCsvSource] = useState("");
  const [csvKeyword, setCsvKeyword] = useState("");
  const [csvSince, setCsvSince] = useState("");

  // Ouvrir l'écran marque les alertes affichées comme lues.
  useEffect(() => {
    markAlertsRead();
  }, [markAlertsRead]);

  const sources = useMemo(() => Array.from(new Set(snapshot.documents.map((d) => d.source))).sort(), [snapshot]);
  const keywords = useMemo(() => Object.keys(snapshot.trends).sort(), [snapshot]);
  const thresholdValue = Number(thresholdInput.replace(",", "."));
  const thresholdValid = thresholdInput.trim() !== "" && Number.isFinite(thresholdValue) && thresholdValue >= 0 && thresholdValue <= 1000;

  return (
    <>
      <Card>
        <div className="section-head">
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <h1>Alertes</h1>
            <span className="muted">
              {alertsWeek
                ? `Semaine ${alertsWeek} (dernière semaine terminée), comparée à la précédente.`
                : "Dernière semaine terminée, comparée à la précédente."}{" "}
              Variations calculées par la couche Intelligence.
            </span>
          </div>
          <div className="segmented" role="group" aria-label="Données utilisées">
            {(["stockage", "demo"] as const).map((s) => (
              <button key={s} type="button" aria-pressed={dataSource === s} onClick={() => setDataSource(s)}>
                {s === "stockage" ? "Données collectées" : "Démo (fictive)"}
              </button>
            ))}
          </div>
        </div>

        <form
          className="rules"
          onSubmit={(e) => {
            e.preventDefault();
            if (thresholdValid) setAlertThreshold(thresholdValue);
          }}
        >
          <label className="field" style={{ maxWidth: 220 }}>
            Seuil de variation (%)
            <span style={{ display: "flex", gap: 8 }}>
              <input
                inputMode="decimal"
                value={thresholdInput}
                onChange={(e) => setThresholdInput(e.target.value)}
                aria-invalid={!thresholdValid}
                style={{ width: 90 }}
              />
              <button type="submit" className="btn-primary" style={{ minHeight: 0, padding: "8px 14px" }} disabled={!thresholdValid}>
                Appliquer
              </button>
            </span>
            {!thresholdValid && <span style={{ color: "#991B1B" }}>Nombre entre 0 et 1000.</span>}
          </label>
          <fieldset className="field" style={{ border: "none" }}>
            <legend>Types d&apos;alerte</legend>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 16, marginTop: 6 }}>
              {LEVELS.map((l) => (
                <label key={l.id} style={{ display: "flex", alignItems: "center", gap: 6 }} title={l.help}>
                  <input type="checkbox" checked={alertLevels.includes(l.id)} onChange={() => toggleAlertLevel(l.id)} />
                  {l.label}
                </label>
              ))}
            </div>
          </fieldset>
        </form>
        <span className="muted">
          Seuil actuel : {alertThreshold} %. Les alertes de prix et le z-score arriveront quand la couche Intelligence les
          fournira.
        </span>

        {alertsError && <div className="error-banner" role="alert">{alertsError}</div>}
        {!alertsError && alerts.length === 0 && (
          <Notice>
            {alertsWeek ? (
              `Aucune variation au-delà de ${alertThreshold} % en ${alertsWeek} par rapport à la semaine précédente.`
            ) : (
              <>
                Aucune alerte : il faut au moins deux semaines terminées de documents datés. Essayez la démo ou{" "}
                <Link href="/collecter">lancez une collecte</Link>.
              </>
            )}
          </Notice>
        )}
        {alerts.length > 0 && (
          <table className="t">
            <thead>
              <tr>
                <th scope="col" style={{ width: "22%" }}>Niveau</th>
                <th scope="col" style={{ width: "16%" }}>Mot-clé</th>
                <th scope="col" style={{ width: "14%" }}>Semaine</th>
                <th scope="col">Détail</th>
              </tr>
            </thead>
            <tbody>
              {alerts.map((a) => (
                <tr key={a.id}>
                  <td>
                    <AlertBadge level={a.level} label={a.label} />
                  </td>
                  <td>{a.keyword}</td>
                  <td>{a.week}</td>
                  <td>{a.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>

      <ReportCard key={projectId} projectId={projectId} />

      <Card>
        <div className="section-head">
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <h2 className="title">Rapport des tendances</h2>
            <span className="muted">
              Indicateurs, tendances, concurrents, SWOT et alertes ({dataSource === "demo" ? "démo fictive" : "données collectées"},
              seuil {alertThreshold} %).
            </span>
          </div>
          <a href={pdfExportUrl(projectId, project, dataSource, alertThreshold)} className="btn-primary" download>
            Télécharger les tendances en PDF
          </a>
        </div>
      </Card>

      <Card>
        <div className="section-head">
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <h2 className="title">Export CSV des documents</h2>
            <span className="muted">Titre, source, URL, date, mots-clés et texte des documents collectés.</span>
          </div>
          <a
            href={csvExportUrl(projectId, { source: csvSource || undefined, keyword: csvKeyword || undefined, since: csvSince || undefined })}
            className="btn-primary"
            download
          >
            Télécharger CSV
          </a>
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 16 }}>
          <label className="field">
            Source
            <select value={csvSource} onChange={(e) => setCsvSource(e.target.value)}>
              <option value="">Toutes</option>
              {sources.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <label className="field">
            Mot-clé
            <select value={csvKeyword} onChange={(e) => setCsvKeyword(e.target.value)}>
              <option value="">Tous</option>
              {keywords.map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
          <label className="field">
            Publié depuis le
            <input type="date" value={csvSince} onChange={(e) => setCsvSince(e.target.value)} />
          </label>
        </div>
        {docs.length === 0 ? (
          <Notice>Aucun document collecté pour l&apos;instant.</Notice>
        ) : (
          <table className="t">
            <thead>
              <tr>
                <th scope="col">Titre</th>
                <th scope="col">Source</th>
                <th scope="col">Mots-clés</th>
              </tr>
            </thead>
            <tbody>
              {docs.slice(0, 50).map((d) => (
                <tr key={d.url || d.title}>
                  <td>{d.title}</td>
                  <td>{d.source}</td>
                  <td>{d.keywords.join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {docs.length > 50 && (
          <span className="muted">Aperçu limité à 50 documents sur {docs.length} : le CSV les contient tous.</span>
        )}
      </Card>
    </>
  );
}
