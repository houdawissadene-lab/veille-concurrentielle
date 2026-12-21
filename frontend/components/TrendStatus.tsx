import type { KeywordChange } from "@/lib/types";

const LABELS: Record<KeywordChange["status"], { text: string; symbol: string; className: string }> = {
  hausse: { text: "Hausse", symbol: "▲", className: "status-up" },
  baisse: { text: "Baisse", symbol: "▼", className: "status-down" },
  stable: { text: "Stable", symbol: "■", className: "status-flat" },
  nouveau: { text: "Nouveau", symbol: "★", className: "status-new" },
  initial: { text: "1re semaine", symbol: "•", className: "status-flat" },
};

/** Statut d'une tendance : symbole + texte, pour ne pas dépendre de la couleur seule. */
export default function TrendStatus({ status }: { status: KeywordChange["status"] }) {
  const s = LABELS[status] ?? LABELS.stable;
  return (
    <span className={`status ${s.className}`}>
      <span aria-hidden="true">{s.symbol}</span> {s.text}
    </span>
  );
}
