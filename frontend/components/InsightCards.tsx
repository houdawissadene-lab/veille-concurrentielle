import Card from "@/components/Card";
import TrendStatus from "@/components/TrendStatus";
import WeeklyTrendChart from "@/components/WeeklyTrendChart";
import { formatDate, formatNumber } from "@/lib/api";
import type { Insights, ToneCounts } from "@/lib/types";

/** Phrases qui résument les chiffres de la page. */
export function SummaryCard({ insights }: { insights: Insights }) {
  return (
    <Card>
      <h2 className="title">En bref</h2>
      <ul style={{ margin: 0, paddingLeft: 20, display: "flex", flexDirection: "column", gap: 6, fontSize: 14 }}>
        {insights.summary.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      <span className="muted">
        Résumé calculé automatiquement. Les thèmes et le ton viennent des mots des titres, car GDELT et Google News ne donnent
        pas le texte complet des articles : à vérifier avant toute décision.
      </span>
    </Card>
  );
}

/** Part de mentions, évolution par semaine et ton pour chaque concurrent. */
export function ShareCard({ insights, weeks }: { insights: Insights; weeks: string[] }) {
  if (insights.competitors.length === 0) return null;
  const counts = Object.fromEntries(
    weeks.map((w) => [w, insights.weekly_competitor_counts[w] ?? {}]).filter(([, row]) => Object.keys(row).length > 0),
  );
  return (
    <Card>
      <h2 className="title">Part de mentions des concurrents</h2>
      {Object.keys(counts).length > 1 && <WeeklyTrendChart counts={counts} />}
      <div style={{ overflowX: "auto" }}>
        <table className="t">
          <thead>
            <tr>
              <th scope="col">Concurrent</th>
              <th scope="col">Part de mentions</th>
              <th scope="col">Dernière semaine terminée</th>
              <th scope="col">Évolution</th>
              <th scope="col">Ton des titres</th>
              <th scope="col">Médias qui en parlent le plus</th>
            </tr>
          </thead>
          <tbody>
            {insights.competitors.map((c) => (
              <tr key={c.competitor}>
                <td style={{ fontWeight: 600 }}>{c.competitor}</td>
                <td>
                  <Bar pct={c.share_pct} />
                  {formatNumber(c.share_pct, 0)} % ({c.documents} articles)
                </td>
                <td>
                  {c.last_week ? `${c.last_week.count} (avant : ${c.last_week.previous_count ?? "—"})` : "—"}
                </td>
                <td>{c.last_week ? <TrendStatus status={c.last_week.status} /> : "—"}</td>
                <td>{toneText(c.tone)}</td>
                <td>
                  {Object.entries(c.publishers).slice(0, 3).map(([name, n]) => `${name} (${n})`).join(", ")}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <span className="muted">
        Un article qui cite plusieurs concurrents compte pour chacun. Chaque recherche renvoie un nombre
        limité d&apos;articles : la part de mentions donne un ordre de grandeur, pas une mesure du marché.
      </span>
    </Card>
  );
}

/** Thèmes repérés dans les titres, au total et par concurrent. */
export function ThemesCard({ insights, documentCount }: { insights: Insights; documentCount: number }) {
  if (insights.themes.length === 0) return null;
  const names = insights.competitors.map((c) => c.competitor);
  const max = insights.themes[0].count;
  return (
    <Card>
      <h2 className="title">Thèmes des articles</h2>
      <div style={{ overflowX: "auto" }}>
        <table className="t">
          <thead>
            <tr>
              <th scope="col">Thème</th>
              <th scope="col">Articles</th>
              {names.map((n) => (
                <th key={n} scope="col">{n}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {insights.themes.map((t) => (
              <tr key={t.theme}>
                <td>{t.theme}</td>
                <td>
                  <Bar pct={(100 * t.count) / max} />
                  {t.count}
                </td>
                {names.map((n) => (
                  <td key={n}>{t.by_competitor[n] ?? 0}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <span className="muted">
        Un article peut avoir plusieurs thèmes. {insights.without_theme} article(s) sur {documentCount} n&apos;ont pas de
        thème reconnu dans leur titre.
      </span>
    </Card>
  );
}

/** Articles à lire en premier, avec la raison du choix. */
export function HighlightsCard({ insights }: { insights: Insights }) {
  if (insights.highlights.length === 0) return null;
  return (
    <Card>
      <h2 className="title">À lire en premier</h2>
      <span className="muted">
        Sujets repris par plusieurs médias d&apos;abord, puis articles récents qui citent plusieurs concurrents ou un thème
        reconnu.
      </span>
      <ol style={{ margin: 0, paddingLeft: 22, display: "flex", flexDirection: "column", gap: 10, fontSize: 14 }}>
        {insights.highlights.map((h) => (
          <li key={h.url || h.title}>
            <a href={h.url} target="_blank" rel="noreferrer">{h.title}</a>
            <div className="muted">
              {h.publisher} · {formatDate(h.published)}
              {h.reasons.length > 0 && ` · ${h.reasons.join(", ")}`}
            </div>
          </li>
        ))}
      </ol>
    </Card>
  );
}

function toneText(t: ToneCounts): string {
  return t.positif + t.negatif === 0 ? "non repéré" : `${t.positif} positif(s), ${t.negatif} négatif(s)`;
}

function Bar({ pct }: { pct: number }) {
  return (
    <div aria-hidden="true" style={{ height: 6, width: 120, background: "#EEEAF8", borderRadius: 3, marginBottom: 4 }}>
      <div style={{ height: 6, width: `${pct}%`, background: "#5B3FD6", borderRadius: 3 }} />
    </div>
  );
}
