"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import Card from "@/components/Card";
import KpiCard, { KpiGrid } from "@/components/KpiCard";
import { HighlightsCard, ShareCard, SummaryCard, ThemesCard } from "@/components/InsightCards";
import Notice from "@/components/Notice";
import SwotGrid from "@/components/SwotGrid";
import TrendStatus from "@/components/TrendStatus";
import WeeklyTrendChart from "@/components/WeeklyTrendChart";
import { formatDate, formatNumber, getDashboard } from "@/lib/api";
import type { CompetitorProfile, Dashboard, DashboardSource, DocItem } from "@/lib/types";
import { API_DOWN_MESSAGE, useFilteredDocs, useVeille } from "@/lib/veille-context";

/** Limites d'affichage : une collecte réelle ramène des centaines de documents. */
const MAX_WEEKS = 13;
const DOCS_PAGE = 20;

/** Texte du document sans son titre ; vide si la source ne donne que le titre (GDELT, Google News). */
function docText(d: DocItem): string {
  const letters = (s: string) => s.replace(/[^\p{L}\p{N}]/gu, "").toLowerCase();
  const text = d.content.startsWith(d.title) ? d.content.slice(d.title.length).replace(/^[\s.]+/, "") : d.content;
  return letters(text) === letters(d.title) ? "" : text;
}

/** Classements techniques du traitement, sans intérêt pour un lecteur. */
const TECHNICAL_TOPICS = ["Matched Keywords", "Uncategorized"];

function realTopics(topics: Record<string, number>): Record<string, number> {
  return Object.fromEntries(Object.entries(topics).filter(([t]) => !TECHNICAL_TOPICS.includes(t)));
}

const SOURCE_LABELS: Record<DashboardSource, string> = {
  stockage: "Données collectées",
  demo: "Démo (fictive)",
};

function topEntries(record: Record<string, number>, n: number): string {
  return Object.entries(record)
    .sort((a, b) => b[1] - a[1])
    .slice(0, n)
    .map(([k]) => k)
    .join(", ");
}

function priceCell(p: CompetitorProfile): string {
  const entries = Object.entries(p.price_stats_by_currency);
  if (!entries.length) return "—";
  return entries
    .map(([cur, s]) => `${formatNumber(s.average)} ${cur} (${formatNumber(s.min)}–${formatNumber(s.max)})`)
    .join(" · ");
}

export default function AnalyserPage() {
  const { projectId, dataVersion, lockOf, markAnalysed, snapshot, dataSource: source, setDataSource: setSource } = useVeille();
  const docs = useFilteredDocs();
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [docLimit, setDocLimit] = useState(DOCS_PAGE);
  const [competitor, setCompetitor] = useState("");

  // Recharge quand on change de projet ou de source ou après une nouvelle collecte.
  useEffect(() => {
    if (!projectId) return;
    let cancelled = false;
    setLoading(true);
    getDashboard(projectId, source)
      .then((d) => {
        if (cancelled) return;
        setData(d);
        setError("");
        setCompetitor((current) =>
          d.competitors.competitors.some((c) => c.competitor === current)
            ? current
            : d.competitors.competitors[0]?.competitor ?? "",
        );
      })
      .catch(() => !cancelled && setError(API_DOWN_MESSAGE))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [projectId, source, dataVersion]);

  // Semaines complétées à 0 par l'Intelligence ; on s'arrête à la dernière semaine terminée.
  const allWeeks = data ? Object.keys(data.weekly_keyword_changes).sort() : [];
  const lastWeek = data?.reference_week ?? undefined;
  const weeks = lastWeek ? allWeeks.filter((w) => w <= lastWeek).slice(-MAX_WEEKS) : [];
  const currentWeekHidden = !!data && allWeeks.includes(data.current_week);
  const chartCounts = Object.fromEntries(
    weeks.map((w) => [w, Object.fromEntries(Object.entries(data!.weekly_keyword_changes[w]).map(([k, c]) => [k, c.count]))]),
  );
  const lastChanges = lastWeek && data ? Object.entries(data.weekly_keyword_changes[lastWeek]) : [];
  const profiles = data?.competitors.competitors ?? [];
  useEffect(() => {
    if (data?.source === "stockage" && !loading) markAnalysed();
  }, [data, loading, markAnalysed]);

  const showTopics = profiles.some((p) => Object.keys(realTopics(p.topics)).length > 0);
  const swot = data && competitor ? data.swot_by_competitor[competitor] : undefined;
  const av = data?.availability;
  // Mots-clés : ceux des tendances hebdomadaires, sinon ceux des documents collectés (sans date).
  const weeklyKeywords = new Set(allWeeks.flatMap((w) => Object.keys(data!.weekly_keyword_changes[w])));
  const keywordCount = weeklyKeywords.size || (source === "stockage" ? Object.keys(snapshot.trends).length : 0);

  return (
    <>
      <Card>
        <div className="section-head">
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <h1>Tableau de bord</h1>
            <span className="muted">
              {data
                ? `${SOURCE_LABELS[data.source]} · ${data.document_count} document(s) · publication la plus récente : ${formatDate(data.latest_publication)}`
                : "Résultats de la couche Intelligence"}
            </span>
          </div>
          <div className="segmented" role="group" aria-label="Données affichées">
            {(Object.keys(SOURCE_LABELS) as DashboardSource[]).map((s) => (
              <button key={s} type="button" aria-pressed={source === s} onClick={() => setSource(s)}>
                {SOURCE_LABELS[s]}
              </button>
            ))}
          </div>
        </div>

        {error && <div className="error-banner" role="alert">{error}</div>}
        {loading && !data && <p className="muted">Chargement…</p>}

        {data && (
          <KpiGrid columns={4}>
            <KpiCard label="Documents analysés" value={data.document_count} />
            <KpiCard label="Concurrents" value={data.competitors.competitor_count} />
            <KpiCard label="Mots-clés suivis" value={keywordCount} />
            <KpiCard label="Semaines terminées" value={weeks.length} />
          </KpiGrid>
        )}

        {data?.source === "demo" && (
          <Notice>Données entièrement fictives (entreprises et liens d&apos;exemple), pour la démonstration.</Notice>
        )}
        {data && !av?.documents && (
          <Notice
            action={
              <button type="button" className="btn-primary" style={{ minHeight: 0, padding: "8px 14px" }} onClick={() => setSource("demo")}>
                Voir la démo
              </button>
            }
          >
            Aucun document collecté pour l&apos;instant. Lancez une collecte dans <Link href="/collecter">Collecter</Link>, ou
            affichez la démo.
          </Notice>
        )}
      </Card>

      {data && av?.documents && <SummaryCard insights={data.insights} />}

      {data && av?.documents && (
        <Card>
          <div className="section-head">
            <h2>Tendances des mots-clés par semaine</h2>
            {lastWeek && <span className="muted">Dernière semaine terminée : {lastWeek}</span>}
          </div>
          {av.dates && weeks.length > 0 ? (
            <>
              {currentWeekHidden && (
                <span className="muted">
                  La semaine en cours ({data.current_week}) n&apos;est pas affichée : elle est incomplète et donnerait de
                  fausses baisses.
                </span>
              )}
              <WeeklyTrendChart counts={chartCounts} />
              <table className="t">
                <thead>
                  <tr>
                    <th scope="col">Mot-clé</th>
                    <th scope="col">Mentions ({lastWeek})</th>
                    <th scope="col">Semaine précédente</th>
                    <th scope="col">Variation</th>
                    <th scope="col">Statut</th>
                  </tr>
                </thead>
                <tbody>
                  {lastChanges
                    .sort((a, b) => b[1].count - a[1].count)
                    .map(([kw, c]) => (
                      <tr key={kw}>
                        <td>{kw}</td>
                        <td>{c.count}</td>
                        <td>{c.previous_count ?? "—"}</td>
                        <td>
                          {c.change === null
                            ? "—"
                            : `${c.change > 0 ? "+" : ""}${c.change}${c.pct_change === null ? "" : ` (${c.pct_change > 0 ? "+" : ""}${formatNumber(c.pct_change, 0)} %)`}`}
                        </td>
                        <td>
                          <TrendStatus status={c.status} />
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </>
          ) : (
            <Notice>
              {av.dates
                ? `Évolution masquée : il faut au moins une semaine terminée avec des documents (semaine en cours : ${data.current_week}).`
                : "Évolution masquée : aucun document n'a de date de publication lisible."}{" "}
              Voir les sources interrogées dans <Link href="/collecter">Collecter</Link>.
            </Notice>
          )}
        </Card>
      )}

      {data && av?.documents && (
        <>
          <ShareCard insights={data.insights} weeks={weeks} />
          <ThemesCard insights={data.insights} documentCount={data.document_count} />
          <HighlightsCard insights={data.insights} />
        </>
      )}

      {data && av?.documents && (
        <Card>
          <div className="section-head">
            <h2>Comparaison et SWOT</h2>
            {profiles.length > 0 && (
              <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}>
                Concurrent
                <select
                  value={competitor}
                  onChange={(e) => setCompetitor(e.target.value)}
                  style={{ padding: "8px 12px", border: "1px solid #E7E3DA", borderRadius: 8 }}
                >
                  {profiles.map((p) => (
                    <option key={p.competitor}>{p.competitor}</option>
                  ))}
                </select>
              </label>
            )}
          </div>
          {profiles.length === 0 ? (
            <Notice>
              Comparaison et SWOT masqués : aucun concurrent n&apos;est identifié dans les documents. Indiquez leurs noms
              dans Configurer (« Concurrents à repérer »), puis relancez une collecte.
            </Notice>
          ) : (
            <>
              <table className="t">
                <thead>
                  <tr>
                    <th scope="col">Concurrent</th>
                    <th scope="col">Documents</th>
                    {showTopics && <th scope="col">Thèmes principaux</th>}
                    {av.prices && <th scope="col">Prix moyen (min–max)</th>}
                    <th scope="col">Dernière publication</th>
                  </tr>
                </thead>
                <tbody>
                  {profiles.map((p) => (
                    <tr key={p.competitor} style={p.competitor === competitor ? { background: "#FBFAF7" } : undefined}>
                      <td style={{ fontWeight: p.competitor === competitor ? 700 : 400 }}>{p.competitor}</td>
                      <td>{p.document_count}</td>
                      {showTopics && <td>{topEntries(realTopics(p.topics), 3)}</td>}
                      {av.prices && <td>{priceCell(p)}</td>}
                      <td>{formatDate(p.latest_publication)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!av.prices && <Notice>Prix masqués : aucun document ne contient de prix.</Notice>}
              <h2 style={{ margin: "8px 0 0", fontSize: 17 }}>SWOT — {competitor}</h2>
              {swot ? <SwotGrid result={swot} /> : <p className="muted">Pas de SWOT pour ce concurrent.</p>}
            </>
          )}
        </Card>
      )}

      {source === "stockage" && docs.length > 0 && (
        <Card>
          <h2 style={{ margin: 0, fontSize: 17 }}>Documents collectés ({docs.length})</h2>
          <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            {docs.slice(0, docLimit).map((d) => (
              <div key={d.url || d.title} className="kpi">
                <div style={{ fontWeight: 700 }}>
                  <a href={d.url} target="_blank" rel="noreferrer">{d.title}</a>{" "}
                  <span style={{ fontWeight: 400, color: "#5E5870", fontSize: 13 }}>({d.source})</span>
                </div>
                {d.keywords.length > 0 && (
                  <div style={{ fontSize: 12, color: "#5E5870", marginTop: 4 }}>Mots-clés : {d.keywords.join(", ")}</div>
                )}
                {docText(d) && <p style={{ fontSize: 13, marginTop: 8 }}>{docText(d)}</p>}
              </div>
            ))}
          </div>
          {docs.length > docLimit && (
            <div>
              <button type="button" className="btn-primary" onClick={() => setDocLimit((n) => n + DOCS_PAGE)}>
                Afficher {DOCS_PAGE} documents de plus
              </button>
            </div>
          )}
        </Card>
      )}
      {!lockOf(5) && (
        <div style={{ display: "flex", justifyContent: "flex-end" }}>
          <Link href="/rapporter" className="btn-primary">Aller au rapport →</Link>
        </div>
      )}
    </>
  );
}
