"use client";

import { useEffect, useState } from "react";

import Card from "@/components/Card";
import Notice from "@/components/Notice";
import { ApiError, formatNumber, getAnalysis, getFacts, putAnalysis } from "@/lib/api";
import type { Analysis, AnalysisData, Fact } from "@/lib/types";
import { useVeille } from "@/lib/veille-context";

/** Point de départ d'un projet sans analyse. */
const DEFAULT_CRITERIA = [
  { id: "demande", name: "Demande", weight: 25, help: "5 : demande déjà visible" },
  { id: "prix", name: "Accessibilité du prix", weight: 25, help: "5 : très abordable" },
  { id: "usage", name: "Facilité d'usage", weight: 20, help: "5 : usage sans contrainte" },
  { id: "concurrence", name: "Place à prendre", weight: 15, help: "5 : peu de concurrents" },
  { id: "risque", name: "Risque maîtrisé", weight: 15, help: "5 : risque faible" },
];

/** Sans hypothèse de croissance : c'est au groupe de la donner. */
const DEFAULT_SCENARIOS = ["Prudent", "Central", "Favorable"].map((name) => ({ name, growth: 0, assumptions: "" }));

const NOTES = [1, 2, 3, 4, 5];

function errorText(e: unknown): string {
  return e instanceof ApiError ? e.message : "L'API ne répond pas. Vérifiez qu'elle est lancée.";
}

/** Remplace l'élément `index` d'une liste. */
function replaced<T>(items: T[], index: number, patch: Partial<T>): T[] {
  return items.map((item, i) => (i === index ? { ...item, ...patch } : item));
}

export default function OpportunitesPage() {
  const { projectId } = useVeille();
  // Repart de zéro à chaque changement de projet.
  return projectId ? <Opportunities key={projectId} projectId={projectId} /> : <p className="muted">Chargement du projet…</p>;
}

function Opportunities({ projectId }: { projectId: string }) {
  const { project } = useVeille();
  const [data, setData] = useState<AnalysisData | null>(null);
  const [draft, setDraft] = useState<Analysis | null>(null);
  const [facts, setFacts] = useState<Fact[]>([]);
  const [newSegment, setNewSegment] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    let cancelled = false;
    Promise.all([getAnalysis(projectId), getFacts(projectId)])
      .then(([analysis, register]) => {
        if (cancelled) return;
        setData(analysis);
        setDraft(analysis.analysis);
        setFacts(register.facts);
      })
      .catch((e) => !cancelled && setError(errorText(e)));
    return () => {
      cancelled = true;
    };
  }, [projectId]);

  if (!data || !draft) {
    return <Card>{error ? <div className="error-banner" role="alert">{error}</div> : <span className="muted">Chargement…</span>}</Card>;
  }

  const base = draft.scenario_base;
  const nextYear = String(new Date().getFullYear() + 1);
  // Un volume seulement : un pourcentage ne se projette pas ainsi.
  const countable = Array.from(new Set(facts.filter((f) => f.category === "marche" && f.unit && f.unit !== "%").map(refOf)));
  const changed = draft !== data.analysis;
  // Une analyse modifiée doit être relue de nouveau.
  const edit = (patch: Partial<Analysis>) => {
    setMessage("");
    setDraft({ ...draft, reviewed: false, ...patch });
  };
  const save = async () => {
    if (draft.recommendations.some((r) => !r.action.trim()) || draft.risks.some((r) => !r.name.trim()) || draft.scenarios.some((s) => !s.name.trim())) {
      setMessage("");
      setError("Chaque recommandation, chaque risque et chaque scénario doit avoir un texte. Complétez ou retirez les lignes vides.");
      return;
    }
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const saved = await putAnalysis(projectId, { ...draft, decisions: draft.decisions.filter((d) => d.trim()) });
      setData(saved);
      setDraft(saved.analysis);
      setMessage("Analyse enregistrée. Le classement, les scénarios et le rapport sont à jour.");
    } catch (e) {
      setError(errorText(e));
    }
    setBusy(false);
  };
  const addSegment = () => {
    const name = newSegment.trim();
    if (!name || draft.segments.some((s) => s.name === name)) return;
    const criteria = draft.criteria.length ? draft.criteria : DEFAULT_CRITERIA;
    edit({
      criteria,
      segments: [...draft.segments, { name, reason: "", facts: [], scores: Object.fromEntries(criteria.map((c) => [c.id, 3])) }],
    });
    setNewSegment("");
  };

  return (
    <>
      <Card>
        <div className="section-head">
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <h1>Opportunités — {project}</h1>
            <span className="muted">
              Les notes et les poids sont vos avis. L&apos;application calcule le classement et relie chaque choix à ses sources.
            </span>
          </div>
          <button type="button" className="btn-primary" disabled={busy || !changed} onClick={save}>
            {busy ? "Enregistrement…" : "Enregistrer"}
          </button>
        </div>
        {error && <div className="error-banner" role="alert">{error}</div>}
        {message && <Notice>{message}</Notice>}
        {changed && <Notice>Modifications non enregistrées. Le classement ci-dessous date du dernier enregistrement.</Notice>}
        {data.ranking.length > 0 && (
          <>
            {!draft.reviewed && <Notice>Analyse proposée, à relire : discutez les notes en groupe avant de l&apos;utiliser.</Notice>}
            <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13 }}>
              <input type="checkbox" checked={draft.reviewed} onChange={(e) => edit({ reviewed: e.target.checked })} />
              Relu et validé par le groupe
            </label>
            <div className="report" aria-label="Classement des segments">
              {data.ranking.map((s, i) => (
                <div key={s.name} className="report-bar" style={{ gridTemplateColumns: "290px minmax(0, 1fr) 80px" }}>
                  <span><strong>{i + 1}.</strong> {s.name}</span>
                  <span className="report-bar-track"><span style={{ width: `${(s.total / 5) * 100}%` }} /></span>
                  <span>{formatNumber(s.total, 2)} / 5</span>
                </div>
              ))}
            </div>
          </>
        )}
      </Card>

      <Card>
        <h2 className="title">Notes par segment</h2>
        {draft.segments.length > 0 ? (
          <div style={{ overflowX: "auto" }}>
            <table className="t">
              <thead>
                <tr>
                  <th scope="col">Segment</th>
                  {draft.criteria.map((c, i) => (
                    <th key={c.id} scope="col">
                      <div>{c.name}</div>
                      <div className="muted" style={{ fontWeight: 400 }}>{c.help}</div>
                      <label style={{ fontWeight: 400 }}>
                        Poids{" "}
                        <input type="number" min={0} max={100} className="score-input" value={c.weight} aria-label={`Poids : ${c.name}`}
                          onChange={(e) => edit({ criteria: replaced(draft.criteria, i, { weight: Math.round(Number(e.target.value)) }) })} />
                      </label>
                    </th>
                  ))}
                  <th scope="col">Action</th>
                </tr>
              </thead>
              <tbody>
                {draft.segments.map((s, i) => (
                  <tr key={s.name}>
                    <td style={{ minWidth: 300 }}>
                      <strong>{s.name}</strong>
                      <textarea className="cell-input" rows={3} maxLength={600} value={s.reason} placeholder="Pourquoi ces notes ?"
                        aria-label={`Justification : ${s.name}`}
                        onChange={(e) => edit({ segments: replaced(draft.segments, i, { reason: e.target.value }) })} />
                      <Sources refs={s.facts} facts={facts} />
                      <AddSource refs={s.facts} facts={facts} label={s.name}
                        onChange={(refs) => edit({ segments: replaced(draft.segments, i, { facts: refs }) })} />
                    </td>
                    {draft.criteria.map((c) => (
                      <td key={c.id}>
                        <NoteSelect value={s.scores[c.id]} label={`${s.name}, ${c.name}`}
                          onChange={(v) => edit({ segments: replaced(draft.segments, i, { scores: { ...s.scores, [c.id]: v } }) })} />
                      </td>
                    ))}
                    <td>
                      <button type="button" className="btn-secondary" onClick={() => edit({ segments: draft.segments.filter((_, j) => j !== i) })}>
                        Retirer
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <span className="muted">Aucun segment pour ce projet. Ajoutez-en un pour commencer.</span>
        )}
        <form style={{ display: "flex", flexWrap: "wrap", gap: 8 }} onSubmit={(e) => { e.preventDefault(); addSegment(); }}>
          <input className="text-input" value={newSegment} maxLength={80} aria-label="Nouveau segment" placeholder="Nouveau segment"
            onChange={(e) => setNewSegment(e.target.value)} />
          <button type="submit" className="btn-secondary" disabled={!newSegment.trim()}>Ajouter un segment</button>
        </form>
      </Card>

      <Card>
        <h2 className="title">Scénarios{draft.scenario_base?.target && ` ${draft.scenario_base.target}`}</h2>
        {countable.length === 0 ? (
          <span className="muted">Un scénario part d&apos;un volume observé. Ajoutez d&apos;abord un fait de marché avec une unité dans Faits sourcés.</span>
        ) : (
          <div className="fact-form">
            <label className="field">
              Fait de départ
              <select value={draft.scenario_base?.fact ?? ""} onChange={(e) => edit({
                scenario_base: e.target.value ? { ...(draft.scenario_base ?? { months: 12, target: nextYear, label: "volume" }), fact: e.target.value } : null,
                scenarios: draft.scenarios.length ? draft.scenarios : DEFAULT_SCENARIOS,
              })}>
                <option value="">Aucun</option>
                {countable.map((r) => <option key={r} value={r}>{r.replace("|", ", ")}</option>)}
              </select>
            </label>
            {base && (
              <>
                <label className="field">
                  Mois couverts par ce fait
                  <input type="number" min={1} max={12} value={base.months} onChange={(e) => edit({ scenario_base: { ...base, months: Math.min(12, Math.max(1, Math.round(Number(e.target.value)))) } })} />
                </label>
                <label className="field">
                  Année visée
                  <input value={base.target} maxLength={20} onChange={(e) => edit({ scenario_base: { ...base, target: e.target.value } })} />
                </label>
                <label className="field">
                  Ce qui est compté
                  <input value={base.label} maxLength={80} onChange={(e) => edit({ scenario_base: { ...base, label: e.target.value } })} />
                </label>
              </>
            )}
          </div>
        )}
        {data.scenarios && (
          <span className="muted inline-sources">
            Départ : {formatNumber(Number(data.scenarios.fact.value), 0)} {data.scenarios.fact.unit} en {data.scenarios.months} mois,
            soit environ {formatNumber(data.scenarios.yearly, 0)} sur une année au même rythme (
            <a href={data.scenarios.fact.source_url} target="_blank" rel="noreferrer" className="source-link">{data.scenarios.fact.source_name}</a>
            ). Les taux de croissance sont des hypothèses, pas des prévisions.
          </span>
        )}
        {base && (
          <>
            <table className="t">
              <thead>
                <tr>
                  <th scope="col">Scénario</th>
                  <th scope="col">Croissance (%)</th>
                  <th scope="col">Volume enregistré ({base.label})</th>
                  <th scope="col">Hypothèses</th>
                  <th scope="col">Action</th>
                </tr>
              </thead>
              <tbody>
                {draft.scenarios.map((s, i) => {
                  const volume = data.scenarios?.scenarios.find((x) => x.name === s.name)?.volume;
                  return (
                    <tr key={i}>
                      <td>
                        <input className="cell-input" value={s.name} maxLength={40} aria-label={`Nom du scénario ${i + 1}`}
                          onChange={(e) => edit({ scenarios: replaced(draft.scenarios, i, { name: e.target.value }) })} />
                      </td>
                      <td>
                        <input type="number" min={-100} max={1000} className="score-input" value={s.growth} aria-label={`Croissance : ${s.name}`}
                          onChange={(e) => edit({ scenarios: replaced(draft.scenarios, i, { growth: Number(e.target.value) }) })} />
                      </td>
                      <td>{volume === undefined ? "À enregistrer" : `environ ${formatNumber(volume, 0)}`}</td>
                      <td>
                        <textarea className="cell-input" rows={2} maxLength={400} value={s.assumptions} aria-label={`Hypothèses : ${s.name}`}
                          onChange={(e) => edit({ scenarios: replaced(draft.scenarios, i, { assumptions: e.target.value }) })} />
                      </td>
                      <td><button type="button" className="btn-secondary" onClick={() => edit({ scenarios: draft.scenarios.filter((_, j) => j !== i) })}>Retirer</button></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <div>
              <button type="button" className="btn-secondary" disabled={draft.scenarios.length >= 6}
                onClick={() => edit({ scenarios: [...draft.scenarios, { name: "", growth: 0, assumptions: "" }] })}>Ajouter un scénario</button>
            </div>
          </>
        )}
      </Card>

      <Card>
        <h2 className="title">Décisions à prendre</h2>
        <label className="field">
          Une décision par ligne, reprises dans le résumé du rapport
          <textarea rows={4} value={draft.decisions.join("\n")} onChange={(e) => edit({ decisions: e.target.value.split("\n").slice(0, 10) })} />
        </label>
      </Card>

      <Card>
        <h2 className="title">Recommandations</h2>
        {draft.recommendations.map((r, i) => (
          <div key={i} className="project">
            <div className="fact-form">
              <label className="field" style={{ gridColumn: "1 / -1" }}>
                Action {i + 1}
                <input value={r.action} maxLength={300} onChange={(e) => edit({ recommendations: replaced(draft.recommendations, i, { action: e.target.value }) })} />
              </label>
              <label className="field">
                Délai
                <input value={r.horizon} maxLength={40} onChange={(e) => edit({ recommendations: replaced(draft.recommendations, i, { horizon: e.target.value }) })} />
              </label>
              <label className="field">
                Indicateur de suivi
                <input value={r.indicator} maxLength={120} onChange={(e) => edit({ recommendations: replaced(draft.recommendations, i, { indicator: e.target.value }) })} />
              </label>
            </div>
            <Sources refs={r.facts} facts={facts} />
            <AddSource refs={r.facts} facts={facts} label={`action ${i + 1}`}
              onChange={(refs) => edit({ recommendations: replaced(draft.recommendations, i, { facts: refs }) })} />
            <div>
              <button type="button" className="btn-secondary" onClick={() => edit({
                recommendations: draft.recommendations.filter((_, j) => j !== i).map((x, j) => ({ ...x, priority: j + 1 })),
              })}>Retirer</button>
            </div>
          </div>
        ))}
        <div>
          <button type="button" className="btn-secondary" disabled={draft.recommendations.length >= 15} onClick={() => edit({
            recommendations: [...draft.recommendations, { priority: draft.recommendations.length + 1, action: "", horizon: "", indicator: "", facts: [] }],
          })}>Ajouter une recommandation</button>
        </div>
      </Card>

      <Card>
        <h2 className="title">Risques</h2>
        <span className="muted">Niveau = probabilité × impact, sur 25.</span>
        {draft.risks.length > 0 && (
          <div style={{ overflowX: "auto" }}>
            <table className="t">
              <thead>
                <tr>
                  <th scope="col">Risque</th>
                  <th scope="col">Probabilité</th>
                  <th scope="col">Impact</th>
                  <th scope="col">Niveau</th>
                  <th scope="col">Réponse proposée</th>
                  <th scope="col">Action</th>
                </tr>
              </thead>
              <tbody>
                {draft.risks.map((r, i) => (
                  <tr key={i}>
                    <td style={{ minWidth: 220 }}>
                      <input className="cell-input" value={r.name} maxLength={80} aria-label={`Nom du risque ${i + 1}`}
                        onChange={(e) => edit({ risks: replaced(draft.risks, i, { name: e.target.value }) })} />
                      <Sources refs={r.facts} facts={facts} />
                      <AddSource refs={r.facts} facts={facts} label={`risque ${i + 1}`}
                        onChange={(refs) => edit({ risks: replaced(draft.risks, i, { facts: refs }) })} />
                    </td>
                    <td><NoteSelect value={r.likelihood} label={`Probabilité du risque ${i + 1}`} onChange={(v) => edit({ risks: replaced(draft.risks, i, { likelihood: v }) })} /></td>
                    <td><NoteSelect value={r.impact} label={`Impact du risque ${i + 1}`} onChange={(v) => edit({ risks: replaced(draft.risks, i, { impact: v }) })} /></td>
                    <td>{r.likelihood * r.impact}</td>
                    <td>
                      <textarea className="cell-input" rows={2} maxLength={300} value={r.mitigation} aria-label={`Réponse au risque ${i + 1}`}
                        onChange={(e) => edit({ risks: replaced(draft.risks, i, { mitigation: e.target.value }) })} />
                    </td>
                    <td><button type="button" className="btn-secondary" onClick={() => edit({ risks: draft.risks.filter((_, j) => j !== i) })}>Retirer</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div>
          <button type="button" className="btn-secondary" disabled={draft.risks.length >= 20} onClick={() => edit({
            risks: [...draft.risks, { name: "", type: "", likelihood: 3, impact: 3, mitigation: "", facts: [] }],
          })}>Ajouter un risque</button>
        </div>
      </Card>
    </>
  );
}

function NoteSelect({ value, label, onChange }: { value: number; label: string; onChange: (value: number) => void }) {
  return (
    <select className="score-input" value={value} aria-label={label} onChange={(e) => onChange(Number(e.target.value))}>
      {NOTES.map((n) => <option key={n} value={n}>{n}</option>)}
    </select>
  );
}

const refOf = (f: Fact) => `${f.subject}|${f.metric}`;

/** Faits qui justifient un choix, avec le lien vers leur source. */
function Sources({ refs, facts }: { refs: string[]; facts: Fact[] }) {
  if (!refs.length) return <div className="muted">Sans source</div>;
  return (
    <div className="muted inline-sources">
      Sources :{" "}
      {refs.map((ref, i) => {
        const fact = facts.find((f) => refOf(f) === ref);
        const label = ref.replace("|", ", ");
        return (
          <span key={ref}>
            {i > 0 && " ; "}
            {fact ? <a href={fact.source_url} target="_blank" rel="noreferrer" className="source-link">{label}</a> : `${label} (fait supprimé)`}
          </span>
        );
      })}
    </div>
  );
}

/** Lie ou délie un fait de la table à un choix. */
function AddSource({ refs, facts, label, onChange }: { refs: string[]; facts: Fact[]; label: string; onChange: (refs: string[]) => void }) {
  return (
    <select className="cell-input" value="" aria-label={`Changer les sources : ${label}`} style={{ marginTop: 6 }}
      onChange={(e) => {
        const ref = e.target.value;
        onChange(refs.includes(ref) ? refs.filter((r) => r !== ref) : [...refs, ref]);
      }}>
      <option value="">Changer les sources…</option>
      {refs.length > 0 && (
        <optgroup label="Retirer">{refs.map((r) => <option key={r} value={r}>{r.replace("|", ", ")}</option>)}</optgroup>
      )}
      {refs.length < 12 && (
        <optgroup label="Ajouter">
          {Array.from(new Set(facts.map(refOf))).filter((r) => !refs.includes(r)).map((r) => <option key={r} value={r}>{r.replace("|", ", ")}</option>)}
        </optgroup>
      )}
    </select>
  );
}
