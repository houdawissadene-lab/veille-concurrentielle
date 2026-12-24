import type { AlertLevel } from "@/lib/types";

const STYLES: Record<AlertLevel, { symbol: string; className: string }> = {
  baisse: { symbol: "▼", className: "status-down" },
  variation: { symbol: "⚠", className: "status-warn" },
  opportunite: { symbol: "★", className: "status-new" },
};

/** Niveau d'alerte : symbole + texte, pas seulement une couleur. */
export default function AlertBadge({ level, label }: { level: AlertLevel; label: string }) {
  const s = STYLES[level];
  return (
    <span className={`status ${s.className}`}>
      <span aria-hidden="true">{s.symbol}</span> {label}
    </span>
  );
}
