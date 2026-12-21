"use client";

import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

// Couleurs + motifs de trait différents : les courbes restent lisibles sans la couleur.
const SERIES_STYLE = [
  { color: "#5B3FD6", dash: undefined },
  { color: "#C2410C", dash: "6 4" },
  { color: "#0F766E", dash: "2 3" },
  { color: "#1F1B2E", dash: "10 4 2 4" },
  { color: "#B45309", dash: "4 2" },
];

/** Mentions par semaine et par mot-clé (données de la couche Intelligence). */
export default function WeeklyTrendChart({ counts }: { counts: Record<string, Record<string, number>> }) {
  const weeks = Object.keys(counts);
  const keywords = Array.from(new Set(weeks.flatMap((w) => Object.keys(counts[w])))).sort();
  const rows = weeks.map((week) => ({ week, ...counts[week] }));

  return (
    <div style={{ width: "100%", height: 280 }}>
      <ResponsiveContainer>
        <LineChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: -16 }}>
          <CartesianGrid stroke="#EEF2F6" vertical={false} />
          <XAxis dataKey="week" tick={{ fontSize: 12, fill: "#5E5870" }} />
          <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: "#5E5870" }} />
          <Tooltip formatter={(value: number, name: string) => [`${value} mention(s)`, name]} />
          <Legend wrapperStyle={{ fontSize: 13 }} />
          {keywords.map((kw, idx) => {
            const style = SERIES_STYLE[idx % SERIES_STYLE.length];
            return (
              <Line
                key={kw}
                type="linear"
                dataKey={kw}
                stroke={style.color}
                strokeDasharray={style.dash}
                strokeWidth={2}
                dot={{ r: 3 }}
                isAnimationActive={false}
              />
            );
          })}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
