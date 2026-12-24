import type { RunItem } from "@/lib/types";

/** Historique des exécutions du pipeline. */
export default function RunHistoryTable({ runs, onOpenLog }: { runs: RunItem[]; onOpenLog: (id: string) => void }) {
  return (
    <div style={{ overflowX: "auto" }}>
      <table className="t">
        <thead>
          <tr>
            <th scope="col" style={{ width: "26%" }}>Exécution</th>
            <th scope="col" style={{ width: "20%" }}>Début</th>
            <th scope="col" style={{ width: "14%" }}>Durée</th>
            <th scope="col" style={{ width: "14%" }}>Statut</th>
            <th scope="col" style={{ width: "13%" }}>Enregistrés</th>
            <th scope="col" style={{ width: "13%" }}>Doublons</th>
            <th scope="col">Journal</th>
          </tr>
        </thead>
        <tbody>
          {runs.length === 0 ? (
            <tr>
              <td colSpan={7} style={{ color: "#64748B", textAlign: "center" }}>
                Aucune collecte lancée pour ce projet. Cliquez sur « Collecter maintenant ».
              </td>
            </tr>
          ) : (
            runs.map((r) => (
              <tr key={r.id}>
                <td style={{ fontFamily: "ui-monospace, monospace", fontSize: 12 }}>{r.id}{r.replay_of && <div className="muted">relance de {r.replay_of}</div>}</td>
                <td>{r.started_at}</td>
                <td>{r.duration}</td>
                <td>
                  {r.status === "Succès" ? <span className="pill-ok">{r.status}</span> : <strong style={{ color: "#B91C1C" }}>{r.status}</strong>}
                </td>
                <td>{r.saved}</td>
                <td>{r.rejected}</td>
                <td>
                  {r.logged ? <button type="button" className="btn-secondary" onClick={() => onOpenLog(r.id)}>Ouvrir</button> : "—"}
                </td>
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
