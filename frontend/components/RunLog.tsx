"use client";

import { useEffect, useState } from "react";

import Notice from "@/components/Notice";
import { formatDate, getRun } from "@/lib/api";
import type { ChangedDoc, RunLogData } from "@/lib/types";
import { useVeille } from "@/lib/veille-context";

/** Journal d'une collecte : recherches exactes, relance et différences avec la précédente. */
export default function RunLog({ runId, onClose }: { runId: string; onClose: () => void }) {
  const { projectId, isCollecting, replay } = useVeille();
  const [log, setLog] = useState<RunLogData | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setLog(null);
    setError("");
    getRun(projectId, runId)
      .then((data) => !cancelled && setLog(data))
      .catch(() => !cancelled && setError("Le journal de cette collecte n'est pas disponible."));
    return () => {
      cancelled = true;
    };
  }, [projectId, runId]);

  return (
    <section className="project" aria-label="Journal de la collecte">
      <div className="section-head">
        <h2>Journal de la collecte{log && ` du ${log.started_at}`}</h2>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          <button type="button" className="btn-secondary" disabled={isCollecting || !log} onClick={() => replay(runId)}>
            {isCollecting ? "Collecte en cours…" : "Relancer les mêmes recherches"}
          </button>
          <button type="button" className="btn-secondary" onClick={onClose}>Fermer</button>
        </div>
      </div>
      {error && <div className="error-banner" role="alert">{error}</div>}
      {!log && !error && <span className="muted">Chargement…</span>}
      {log && (
        <>
          {log.changes ? (
            <>
              <Notice>
                Par rapport à la collecte du {log.changes.previous_started_at} : {log.changes.new_count} nouveau(x)
                document(s), {log.changes.gone_count} qui ne sortent plus, {log.changes.same_count} identiques.
                Comparaison sur les {log.changes.compared_queries} recherches qui ont répondu les deux fois, sur {log.changes.total_queries}.
              </Notice>
              <Changed title="Nouveaux" documents={log.changes.new} total={log.changes.new_count} />
              <Changed title="Ne sortent plus" documents={log.changes.gone} total={log.changes.gone_count} />
            </>
          ) : (
            <span className="muted">
              Pas de comparaison : aucune collecte plus ancienne n&apos;a reçu de réponse aux mêmes recherches.
            </span>
          )}
          <div style={{ overflowX: "auto" }}>
            <table className="t">
              <thead>
                <tr>
                  <th scope="col">Source</th>
                  <th scope="col">Recherche exacte</th>
                  <th scope="col">Lus</th>
                  <th scope="col">Gardés</th>
                </tr>
              </thead>
              <tbody>
                {log.queries.map((q) => (
                  <tr key={q.url}>
                    <td>{q.name}</td>
                    <td style={{ wordBreak: "break-word", fontSize: 12 }}>
                      <a href={q.url} target="_blank" rel="noreferrer" dir="auto">{q.query || q.url}</a>
                    </td>
                    <td>{q.error || q.read}</td>
                    <td>{q.documents}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

function Changed({ title, documents, total }: { title: string; documents: ChangedDoc[]; total: number }) {
  if (!documents.length) return null;
  return (
    <details>
      <summary style={{ cursor: "pointer", fontSize: 14, fontWeight: 600 }}>
        {title} ({documents.length < total ? `${documents.length} affichés sur ${total}` : total})
      </summary>
      <ul style={{ margin: "8px 0 0", paddingLeft: 18, fontSize: 13 }}>
        {documents.map((d) => (
          <li key={d.url || d.title} dir="auto">
            <a href={d.url} target="_blank" rel="noreferrer">{d.title}</a> {d.published && formatDate(d.published)}
          </li>
        ))}
      </ul>
    </details>
  );
}
