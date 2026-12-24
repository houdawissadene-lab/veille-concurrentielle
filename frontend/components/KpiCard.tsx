type Props = {
  label: string;
  value: React.ReactNode;
  color?: string;
  size?: number;
};

/** Carte d'indicateur : un libellé et une valeur. */
export default function KpiCard({ label, value, color, size }: Props) {
  return (
    <div className="kpi">
      <div className="kpi-label">{label}</div>
      <div className="kpi-value" style={{ color, fontSize: size }}>
        {value}
      </div>
    </div>
  );
}

export function KpiGrid({ columns, children }: { columns: number; children: React.ReactNode }) {
  return (
    <div className="kpi-grid" style={{ ["--cols" as string]: columns } as React.CSSProperties}>
      {children}
    </div>
  );
}
