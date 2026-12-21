import type { SwotResult } from "@/lib/types";

const QUADRANTS = [
  { key: "strengths", label: "Forces" },
  { key: "weaknesses", label: "Faiblesses" },
  { key: "opportunities", label: "Opportunités" },
  { key: "threats", label: "Menaces" },
] as const;

/** SWOT d'un concurrent, chaque proposition avec ses sources. */
export default function SwotGrid({ result }: { result: SwotResult }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {result.requires_human_review && (
        <span className="muted">
          Propositions automatiques ({result.method === "keyword_rules" ? "règles sur mots-clés" : result.method}), à relire
          avant toute décision.
        </span>
      )}
      <div className="swot-grid">
        {QUADRANTS.map(({ key, label }) => {
          const findings = result.swot[key] ?? [];
          return (
            <div key={key} className={`swot swot-${key}`}>
              <h3>
                {label} <span className="muted">({findings.length})</span>
              </h3>
              {findings.length === 0 ? (
                <p className="muted">Preuves insuffisantes.</p>
              ) : (
                <ul>
                  {findings.map((f, i) => (
                    <li key={`${key}-${i}`}>
                      {f.statement}
                      {f.source_ids.map((id) => {
                        const src = result.sources[id];
                        return src ? (
                          <a key={id} href={src.url} target="_blank" rel="noreferrer" className="source-link">
                            Source : {src.title}
                          </a>
                        ) : null;
                      })}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
