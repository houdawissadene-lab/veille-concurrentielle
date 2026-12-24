"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import Card from "@/components/Card";
import Notice from "@/components/Notice";
import {
  ApiError, getAgents, putReportReview, removeStatement, startReportAgent, startSearchAgent, stopAgent,
} from "@/lib/api";
import { LANGUAGES, type AgentJob, type AgentReport, type AgentsData, type Language, type SearchPlan } from "@/lib/types";
import { useVeille } from "@/lib/veille-context";

const REFRESH_MS = 2000;
const LANGUAGE_LABELS: Record<Language, string> = { fr: "Français", en: "Anglais", ar: "Arabe" };
const PARTS: Record<number, string> = {
  1: "Résumé", 2: "Vue du marché", 3: "Concurrents", 4: "Produits et prix", 5: "Technologie et innovation",
  6: "Clients et médias", 7: "Risques", 9: "Opportunités",
};

function errorText(e: unknown): string {
  return e instanceof ApiError ? e.message : "L'API ne répond pas. Vérifiez qu'elle est lancée.";
}

export default function AgentsPage() {
  const { projectId } = useVeille();
  // Repart de zéro à chaque changement de projet.
  return projectId ? <Agents key={projectId} projectId={projectId} /> : <p className="muted">Chargement du projet…</p>;
}

function Agents({ projectId }: { projectId: string }) {
  const { project, setDomains, setGeography } = useVeille();
  const [data, setData] = useState<AgentsData | null>(null);
  const [chosen, setChosen] = useState<string | null>(null);
  const [languages, setLanguages] = useState<Language[]>(["fr"]);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => setData(await getAgents(projectId)), [projectId]);
  useEffect(() => {
    load().catch((e) => setError(errorText(e)));
  }, [load]);

  const running = data?.job?.state === "en cours";
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => load().catch((e) => setError(errorText(e))), REFRESH_MS);
    return () => clearInterval(timer);
  }, [running, load]);

  const act = async (action: () => Promise<unknown>, done = "") => {
    setError("");
    setMessage("");
    try {
      await action();
      await load();
      setMessage(done);
    } catch (e) {
      setError(errorText(e));
    }
  };

  if (!data) {
    return <Card>{error ? <div className="error-banner" role="alert">{error}</div> : <span className="muted">Chargement…</span>}</Card>;
  }
  const model = chosen ?? data.models?.[0] ?? "";

  return (
    <>
      <Card>
        <h1>Agents IA — {project}</h1>
        <span className="muted">
          Deux agents vous aident : l&apos;un construit et essaie les recherches, l&apos;autre rédige la synthèse du rapport.
          Le modèle tourne sur votre ordinateur avec Ollama : c&apos;est gratuit et sans clé.
        </span>
        {data.models === null && (
          <Notice action={<button type="button" className="btn-secondary" onClick={() => act(load)}>Vérifier de nouveau</button>}>
            Ollama ne répond pas. Ouvrez Ollama sur cet ordinateur, puis vérifiez de nouveau. Sans lui, l&apos;agent de recherche suit
            des règles fixes, et le reste de l&apos;application marche normalement.
          </Notice>
        )}
        {data.models?.length === 0 && (
          <Notice action={<button type="button" className="btn-secondary" onClick={() => act(load)}>Vérifier de nouveau</button>}>
            Ollama répond, mais aucun modèle n&apos;est installé. Dans un terminal, lancez : <code>ollama pull llama3.2</code>
          </Notice>
        )}
        {!!data.models?.length && (
          <label className="field" style={{ maxWidth: 320 }}>
            Modèle
            <select value={model} disabled={running} onChange={(e) => setChosen(e.target.value)}>
              {data.models.map((m) => <option key={m} value={m}>{m}</option>)}
              <option value="">Aucun : règles fixes (recherche seulement)</option>
            </select>
          </label>
        )}
        {model === "llama3.2:1b" && (
          <Notice>Ce petit modèle recopie souvent les faits au lieu de rédiger. <code>ollama pull llama3.2</code> donne de meilleures phrases.</Notice>
        )}
        {error && <div className="error-banner" role="alert">{error}</div>}
        {message && <Notice>{message}</Notice>}
        {data.job && <JobView job={data.job} onStop={() => act(() => stopAgent(projectId), "Arrêt demandé : l'agent finit son étape en cours.")} />}
      </Card>

      <Card>
        <div className="section-head">
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <h2 className="title">Agent de recherche</h2>
            <span className="muted">
              Il propose des mots par domaine, lance la vraie recherche, mesure les articles pertinents et corrige.
              Il ne change rien sans votre accord.
            </span>
          </div>
          <button type="button" className="btn-primary" disabled={running || !languages.length}
            onClick={() => act(() => startSearchAgent(projectId, model, languages))}>
            {model ? "Lancer avec le modèle" : "Lancer avec les règles fixes"}
          </button>
        </div>
        <fieldset style={{ border: "none", display: "flex", gap: 16, fontSize: 13 }}>
          <legend style={{ marginBottom: 4 }}>Langues à chercher</legend>
          {LANGUAGES.map((l) => (
            <label key={l} style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <input type="checkbox" checked={languages.includes(l)} disabled={running}
                onChange={() => setLanguages(LANGUAGES.filter((x) => (x === l ? !languages.includes(l) : languages.includes(x))))} />
              {LANGUAGE_LABELS[l]}
            </label>
          ))}
        </fieldset>
        {data.search && <Plan plan={data.search} disabled={running} onApply={() => {
          setDomains(data.search!.domains);
          setGeography(data.search!.geography);
          setMessage("Recherches enregistrées dans Configurer. Elles serviront à la prochaine collecte.");
        }} />}
      </Card>

      <Card>
        <div className="section-head">
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <h2 className="title">Agent de rapport</h2>
            <span className="muted">
              Il rédige à partir de vos faits et des articles collectés ({data.evidence_count} source(s) disponibles). Une phrase
              sans source réelle, ou qui en dit plus que sa source, est refusée.
            </span>
          </div>
          <button type="button" className="btn-primary" disabled={running || !model || !data.evidence_count}
            onClick={() => act(() => startReportAgent(projectId, model))}>
            Rédiger la synthèse
          </button>
        </div>
        {!model && <span className="muted">Cet agent a besoin d&apos;un modèle. Sans lui, le rapport en 10 parties reste complet, sans synthèse rédigée.</span>}
        {!data.evidence_count && (
          <Notice>Aucune source pour l&apos;instant : <Link href="/faits">saisissez des faits</Link> ou <Link href="/collecter">lancez une collecte</Link>.</Notice>
        )}
        {data.report && (
          <Draft
            draft={data.report}
            onReview={(reviewed) => act(() => putReportReview(projectId, reviewed))}
            onRemove={(id) => act(() => removeStatement(projectId, id), "Phrase retirée du rapport.")}
          />
        )}
      </Card>
    </>
  );
}

function JobView({ job, onStop }: { job: AgentJob; onStop: () => void }) {
  const running = job.state === "en cours";
  return (
    <section className="project" aria-label="Travail de l'agent">
      <div className="section-head">
        <strong>Agent de {job.agent} : {job.state} ({job.seconds} s)</strong>
        {running && <button type="button" className="btn-secondary" onClick={onStop}>Arrêter</button>}
      </div>
      {job.error && <div className="error-banner" role="alert">{job.error}</div>}
      <details open={running}>
        <summary style={{ cursor: "pointer", fontSize: 13 }}>{running ? job.steps.at(-1) ?? "Démarrage…" : `${job.steps.length} étapes`}</summary>
        <ol className="muted" style={{ margin: "8px 0 0", paddingLeft: 24 }}>
          {job.steps.map((s, i) => <li key={i}>{s}</li>)}
        </ol>
      </details>
    </section>
  );
}

function Plan({ plan, disabled, onApply }: { plan: SearchPlan; disabled: boolean; onApply: () => void }) {
  return (
    <>
      <span className="muted">Proposition du {plan.generated_at}, {plan.model ? `avec ${plan.model}` : "avec les règles fixes"}.</span>
      {plan.notes.map((n) => <Notice key={n}>{n}</Notice>)}
      <div style={{ overflowX: "auto" }}>
        <table className="t">
          <thead>
            <tr>
              <th scope="col">Domaine</th>
              <th scope="col">Recherche gardée</th>
              <th scope="col">Articles pertinents</th>
              <th scope="col">Décision</th>
            </tr>
          </thead>
          <tbody>
            {plan.results.map((r) => {
              const kept = r.tries[r.kept];
              return (
                <tr key={`${r.domain}-${r.language}`}>
                  <td><strong>{r.domain}</strong><div className="muted">{LANGUAGE_LABELS[r.language]}</div></td>
                  <td style={{ overflowWrap: "anywhere" }}>
                    {kept.query}
                    <details style={{ marginTop: 6 }}>
                      <summary className="muted" style={{ cursor: "pointer" }}>{r.tries.length} essai(s)</summary>
                      <ol className="muted" style={{ margin: "6px 0 0", paddingLeft: 20 }}>
                        {r.tries.map((t, i) => (
                          <li key={i}>
                            {t.change} : {t.error || `${t.relevant} pertinent(s) sur ${t.read}`}{i === r.kept && " (gardé)"}
                            {t.examples.length > 0 && <div>Exemples : {t.examples.slice(0, 3).join(" ; ")}</div>}
                          </li>
                        ))}
                      </ol>
                    </details>
                  </td>
                  <td>{kept.error ? "—" : `${kept.relevant} sur ${kept.read}`}</td>
                  <td>{r.verdict}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div>
        <button type="button" className="btn-primary" disabled={disabled} onClick={onApply}>Utiliser ces recherches</button>
      </div>
      <span className="muted">Cela remplace les recherches par domaine du projet. Relisez les mots proposés dans Configurer, surtout les traductions.</span>
    </>
  );
}

function Draft({ draft, onReview, onRemove }: { draft: AgentReport; onReview: (v: boolean) => void; onRemove: (id: string) => void }) {
  const parts = Array.from(new Set(draft.statements.map((s) => s.part))).sort((a, b) => a - b);
  return (
    <>
      <span className="muted">
        Rédigé le {draft.generated_at} avec {draft.model} : {draft.statements.length} phrase(s) gardée(s), {draft.rejected.length} refusée(s).
        Elles apparaissent en tête de chaque partie du rapport, dans <Link href="/rapporter">Rapporter</Link>.
      </span>
      <Notice>
        Le contrôle vérifie les chiffres, les noms et les mots, pas le sens exact. Relisez chaque phrase avec sa source.
      </Notice>
      {draft.statements.length > 0 && (
        <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13 }}>
          <input type="checkbox" checked={draft.reviewed} onChange={(e) => onReview(e.target.checked)} />
          J&apos;ai relu toutes les phrases avec leur source
        </label>
      )}
      {parts.map((part) => (
        <section key={part}>
          <h3 style={{ margin: "0 0 8px", fontSize: 15 }}>{part}. {PARTS[part]}</h3>
          <ul style={{ margin: 0, paddingLeft: 20, display: "flex", flexDirection: "column", gap: 10 }}>
            {draft.statements.filter((s) => s.part === part).map((s) => (
              <li key={s.id}>
                {s.text}{" "}
                <button type="button" className="btn-secondary" style={{ padding: "2px 8px", minHeight: 0 }} aria-label={`Retirer : ${s.text}`} onClick={() => onRemove(s.id)}>Retirer</button>
                {s.sources.length ? s.sources.map((source) => (
                  <div key={source.text} className="muted inline-sources">
                    Source : {source.url ? <a href={source.url} target="_blank" rel="noreferrer" className="source-link">{source.text}</a> : source.text}
                  </div>
                )) : <div className="muted">Source modifiée ou supprimée depuis : cette phrase n&apos;est plus dans le rapport.</div>}
              </li>
            ))}
          </ul>
        </section>
      ))}
      {draft.rejected.length > 0 && (
        <details>
          <summary style={{ cursor: "pointer", fontSize: 13 }}>Voir les {draft.rejected.length} phrase(s) refusée(s)</summary>
          <ul className="muted" style={{ paddingLeft: 20 }}>
            {draft.rejected.map((r, i) => <li key={i}>{PARTS[r.part]} : « {r.text} » Raison : {r.reason}.</li>)}
          </ul>
        </details>
      )}
    </>
  );
}
