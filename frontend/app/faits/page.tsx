"use client";

import { useCallback, useEffect, useState } from "react";

import Card from "@/components/Card";
import Notice from "@/components/Notice";
import { ApiError, factsExportUrl, formatDate, getFacts, importFacts, postFact, putFact, removeFact } from "@/lib/api";
import type { Fact, FactBody, FactsData } from "@/lib/types";
import { useVeille } from "@/lib/veille-context";

function today(): string {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function emptyFact(): FactBody {
  return {
    category: "marche", subject: "", metric: "", value: "", unit: "", segment: "", period: "",
    source_name: "", source_url: "", source_date: null, collected_on: today(), confidence: "moyenne",
    verified: false, note: "", key_indicator: false, definition: "",
  };
}

const CONFIDENCE_CLASS: Record<string, string> = { elevee: "status-up", moyenne: "status-warn", faible: "status-down" };

function errorText(e: unknown): string {
  return e instanceof ApiError ? e.message : "L'API ne répond pas. Vérifiez qu'elle est lancée.";
}

/** « 215000 » → « 215 000 » ; un texte reste tel quel. */
function displayValue(f: Fact): string {
  if (!f.unit) return f.value;
  return `${Number(f.value).toLocaleString("fr-FR", { maximumFractionDigits: 4 })} ${f.unit}`;
}

/** Excel en français enregistre souvent en Windows-1252 plutôt qu'en UTF-8. */
async function readText(file: File): Promise<string> {
  const bytes = await file.arrayBuffer();
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return new TextDecoder("windows-1252").decode(bytes);
  }
}

export default function FaitsPage() {
  const { projectId } = useVeille();
  // Repart de zéro à chaque changement de projet.
  return projectId ? <Facts key={projectId} projectId={projectId} /> : <p className="muted">Chargement du projet…</p>;
}

function Facts({ projectId }: { projectId: string }) {
  const { project } = useVeille();
  const [data, setData] = useState<FactsData | null>(null);
  const [category, setCategory] = useState("");
  const [toReview, setToReview] = useState(false);
  const [editing, setEditing] = useState<{ id: string | null; body: FactBody } | null>(null);
  const [deleting, setDeleting] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => setData(await getFacts(projectId)), [projectId]);
  useEffect(() => {
    load().catch((e) => setError(errorText(e)));
  }, [load]);

  const act = async (action: () => Promise<string>) => {
    setError("");
    setMessage("");
    try {
      const done = await action();
      await load();
      setMessage(done);
      return true;
    } catch (e) {
      setError(errorText(e));
      return false;
    }
  };

  const facts = data?.facts ?? [];
  const shown = facts.filter((f) => (!category || f.category === category) && (!toReview || !f.verified));
  const verified = facts.filter((f) => f.verified).length;

  return (
    <>
      <Card>
        <div className="section-head">
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <h1>Faits — {project}</h1>
            <span className="muted">
              Chiffres et constats saisis à la main, chacun avec sa source. {facts.length} fait(s), dont {verified} relu(s).
            </span>
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            <button type="button" className="btn-secondary" onClick={() => setEditing({ id: null, body: emptyFact() })}>
              Ajouter un fait
            </button>
            <label className="btn-secondary file-button">
              Importer un CSV
              <input
                type="file"
                accept=".csv,text/csv"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = "";
                  if (file) {
                    act(async () => {
                      const r = await importFacts(projectId, await readText(file));
                      return `${r.added} fait(s) ajouté(s), ${r.updated} remplacé(s).`;
                    });
                  }
                }}
              />
            </label>
            <a href={factsExportUrl(projectId)} className="btn-secondary" style={{ textDecoration: "none" }} download>Exporter en CSV</a>
          </div>
        </div>

        {error && <div className="error-banner" role="alert">{error}</div>}
        {message && <div role="status"><Notice>{message}</Notice></div>}
        {verified < facts.length && (
          <Notice>
            {facts.length - verified} fait(s) à relire : ouvrez la source, comparez, puis cochez « Relu ».
          </Notice>
        )}

        {editing && data && (
          <FactForm
            key={editing.id ?? "nouveau"}
            initial={editing.body}
            data={data}
            onCancel={() => setEditing(null)}
            onSave={async (body) => {
              const ok = await act(async () => {
                if (editing.id) await putFact(projectId, editing.id, body);
                else await postFact(projectId, body);
                return "Fait enregistré.";
              });
              if (ok) setEditing(null);
            }}
          />
        )}

        {data && facts.length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 16, alignItems: "center", fontSize: 13 }}>
            <label>
              Catégorie{" "}
              <select value={category} onChange={(e) => setCategory(e.target.value)} className="text-input" style={{ minWidth: 0 }}>
                <option value="">Toutes</option>
                {Object.entries(data.categories).map(([id, label]) => (
                  <option key={id} value={id}>{label} ({facts.filter((f) => f.category === id).length})</option>
                ))}
              </select>
            </label>
            <label style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <input type="checkbox" checked={toReview} onChange={(e) => setToReview(e.target.checked)} />
              Seulement à relire
            </label>
          </div>
        )}

        {data && (shown.length ? (
          <div style={{ overflowX: "auto" }}>
            <table className="t">
              <thead>
                <tr>
                  <th scope="col">Sujet</th>
                  <th scope="col">Mesure</th>
                  <th scope="col">Valeur</th>
                  <th scope="col">Source</th>
                  <th scope="col">Confiance</th>
                  <th scope="col">Relu</th>
                  <th scope="col">Actions</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((f) => (
                  <tr key={f.id}>
                    <td>
                      <strong>{f.subject}</strong>{f.key_indicator && <span className="status status-new" style={{ marginLeft: 6 }}>Indicateur clé</span>}
                      <div className="muted">{[data.categories[f.category], f.segment].filter(Boolean).join(" · ")}</div>
                    </td>
                    <td>
                      {f.metric}
                      {f.period && <div className="muted">{f.period}</div>}
                    </td>
                    <td style={{ minWidth: 110 }}>{displayValue(f)}</td>
                    <td style={{ maxWidth: 300 }}>
                      <a href={f.source_url} target="_blank" rel="noreferrer" className="source-link">{f.source_name}</a>
                      <div className="muted">
                        {f.source_date && `publié le ${formatDate(f.source_date)}, `}lu le {formatDate(f.collected_on)}
                      </div>
                      {f.note && <div className="muted">{f.note}</div>}
                    </td>
                    <td><span className={`status ${CONFIDENCE_CLASS[f.confidence]}`}>{data.confidences[f.confidence]}</span></td>
                    <td>
                      <input
                        type="checkbox"
                        checked={f.verified}
                        aria-label={`Relu : ${f.subject}, ${f.metric}`}
                        onChange={(e) => {
                          const { id, ...body } = f;
                          const checked = e.target.checked;
                          act(async () => {
                            await putFact(projectId, id, { ...body, verified: checked });
                            return checked ? "Fait marqué comme relu." : "Fait à relire.";
                          });
                        }}
                      />
                    </td>
                    <td>
                      {deleting === f.id ? (
                        <div style={{ display: "flex", gap: 6 }}>
                          <button type="button" className="btn-danger" onClick={() => act(async () => {
                            await removeFact(projectId, f.id);
                            setDeleting(null);
                            return "Fait supprimé.";
                          })}>Confirmer</button>
                          <button type="button" className="btn-secondary" onClick={() => setDeleting(null)}>Annuler</button>
                        </div>
                      ) : (
                        <div style={{ display: "flex", gap: 6 }}>
                          <button type="button" className="btn-secondary" onClick={() => {
                            const { id, ...body } = f;
                            setEditing({ id, body });
                            window.scrollTo({ top: 0 });
                          }}>Modifier</button>
                          <button type="button" className="btn-secondary" onClick={() => setDeleting(f.id)}>Supprimer</button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <span className="muted">
            {facts.length ? "Aucun fait avec ces filtres." : "Aucun fait pour ce projet. Ajoutez-en un, ou importez un fichier CSV."}
          </span>
        ))}
      </Card>
    </>
  );
}

function FactForm({ initial, data, onSave, onCancel }: {
  initial: FactBody;
  data: FactsData;
  onSave: (body: FactBody) => Promise<void>;
  onCancel: () => void;
}) {
  const [fact, setFact] = useState(initial);
  const [busy, setBusy] = useState(false);
  const set = (patch: Partial<FactBody>) => setFact((f) => ({ ...f, ...patch }));
  const text = (field: "subject" | "metric" | "value" | "unit" | "segment" | "period" | "source_name" | "source_url",
    label: string, required: boolean, placeholder = "") => (
    <label className="field">
      {label}{required ? "" : " (optionnel)"}
      <input value={fact[field]} required={required} placeholder={placeholder} type={field === "source_url" ? "url" : "text"}
        onChange={(e) => set({ [field]: e.target.value })} />
    </label>
  );

  return (
    <form
      className="project"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        await onSave(fact);
        setBusy(false);
      }}
    >
      <div className="fact-form">
        <label className="field">
          Catégorie
          <select value={fact.category} onChange={(e) => set({ category: e.target.value })}>
            {Object.entries(data.categories).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
        </label>
        {text("subject", "Sujet", true, "Un produit, une marque ou un pays")}
        {text("metric", "Mesure", true, "Prix de départ")}
        {text("value", "Valeur", true, "1 250")}
        {text("unit", "Unité", false, "MAD")}
        {text("segment", "Segment, ou sous-thème de la technologie", false, "Entrée de gamme")}
        {text("period", "Période mesurée", false, "janvier-novembre 2026")}
        {text("source_name", "Source", true, "Site officiel de la marque")}
        {text("source_url", "Adresse de la source", true, "https://…")}
        <label className="field">
          Date de publication (optionnel)
          <input type="date" value={fact.source_date ?? ""} onChange={(e) => set({ source_date: e.target.value || null })} />
        </label>
        <label className="field">
          Source lue le
          <input type="date" required value={fact.collected_on} onChange={(e) => set({ collected_on: e.target.value })} />
        </label>
        <label className="field">
          Confiance
          <select value={fact.confidence} onChange={(e) => set({ confidence: e.target.value })}>
            {Object.entries(data.confidences).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
        </label>
      </div>
      <label className="field">
        Note (optionnel)
        <textarea rows={2} maxLength={600} value={fact.note} onChange={(e) => set({ note: e.target.value })} />
      </label>
      <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13 }}>
        <input type="checkbox" checked={fact.verified} onChange={(e) => set({ verified: e.target.checked })} />
        Relu : j&apos;ai comparé la valeur avec la source
      </label>
      <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13 }}>
        <input type="checkbox" checked={fact.key_indicator} onChange={(e) => set({ key_indicator: e.target.checked })} />
        Indicateur clé : à reprendre dans le résumé et le tableau de bord du rapport (6 au plus)
      </label>
      {fact.key_indicator && (
        <label className="field">
          Ce que mesure cet indicateur (optionnel)
          <input value={fact.definition} maxLength={200} onChange={(e) => set({ definition: e.target.value })} />
        </label>
      )}
      <div style={{ display: "flex", gap: 8 }}>
        <button type="submit" className="btn-primary" disabled={busy}>Enregistrer</button>
        <button type="button" className="btn-secondary" onClick={onCancel}>Annuler</button>
      </div>
    </form>
  );
}
