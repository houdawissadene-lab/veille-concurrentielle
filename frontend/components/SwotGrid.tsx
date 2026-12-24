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
                      <SourceLinks ids={f.source_ids} sources={result.sources} />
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

/** Première source visible, les autres à déplier. */
function SourceLinks({ ids, sources }: { ids: string[]; sources: SwotResult["sources"] }) {
  const links = ids.filter((id) => sources[id]).map((id) => (
    <a key={id} href={sources[id].url} target="_blank" rel="noreferrer" className="source-link">
      {sources[id].title}
    </a>
  ));
  return (
    <>
      {links[0]}
      {links.length > 1 && (
        <details>
          <summary className="muted" style={{ cursor: "pointer" }}>{links.length - 1} autre(s) exemple(s)</summary>
          {links.slice(1)}
        </details>
      )}
    </>
  );
}
