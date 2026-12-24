"use client";

import { useState } from "react";

import Card from "@/components/Card";
import Notice from "@/components/Notice";
import WeeklyTrendChart from "@/components/WeeklyTrendChart";
import { getReport, reportExportUrl } from "@/lib/api";
import type { Report, ReportBlock, ReportCell } from "@/lib/types";

/** Rapport de veille en 10 parties : affichage à l'écran et version PDF. */
export default function ReportCard({ projectId }: { projectId: string }) {
  const [report, setReport] = useState<Report | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const show = async () => {
    setLoading(true);
    setError("");
    try {
      setReport(await getReport(projectId));
    } catch {
      setError("Le rapport n'a pas pu être préparé. Vérifiez que l'API est lancée.");
    }
    setLoading(false);
  };

  return (
    <Card>
      <div className="section-head">
        <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          <h2 className="title">Rapport de veille en 10 parties</h2>
          <span className="muted">
            Marché, concurrents, prix, technologie, clients, risques, indicateurs et opportunités. Chaque constat renvoie à sa source.
          </span>
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          <button type="button" className="btn-secondary" disabled={loading} onClick={report ? () => setReport(null) : show}>
            {loading ? "Préparation…" : report ? "Masquer" : "Lire à l'écran"}
          </button>
          <a href={reportExportUrl(projectId)} className="btn-primary" download>Télécharger le rapport PDF</a>
        </div>
      </div>
      {error && <div className="error-banner" role="alert">{error}</div>}
      {report && (
        <article className="report" aria-label={report.title}>
          <p className="muted">Généré le {report.generated_at}. Les numéros entre crochets mènent au registre des sources.</p>
          {report.sections.map((section) => (
            <section key={section.number}>
              <h3>{section.number}. {section.title}</h3>
              {section.blocks.map((block, i) => <Block key={i} block={block} />)}
            </section>
          ))}
        </article>
      )}
    </Card>
  );
}

/** Transforme « [12] » en lien vers la ligne 12 du registre. */
function withCitations(text: string): React.ReactNode {
  return text.split(/(\[\d+\])/).map((part, i) =>
    i % 2 ? <a key={i} href={`#source-${part.slice(1, -1)}`} className="source-link">{part}</a> : part);
}

function cellContent(cell: ReportCell): React.ReactNode {
  return typeof cell === "string"
    ? withCitations(cell)
    : <a href={cell.url} target="_blank" rel="noreferrer" className="source-link">{cell.text}</a>;
}

function Block({ block }: { block: ReportBlock }) {
  switch (block.type) {
    case "text":
      return <p>{withCitations(block.text)}</p>;
    case "missing":
      return <Notice>Donnée manquante. {block.text}</Notice>;
    case "subtitle":
      return <h4>{block.text}</h4>;
    case "list":
      return <ul>{block.items.map((item, i) => <li key={i}>{withCitations(item)}</li>)}</ul>;
    case "table": {
      const isRegister = block.headers[0] === "N°";
      return (
        <div style={{ overflowX: "auto" }}>
          <table className="t">
            <thead>
              <tr>{block.headers.map((h) => <th key={h} scope="col">{h}</th>)}</tr>
            </thead>
            <tbody>
              {block.rows.map((row, i) => (
                <tr key={i} id={isRegister ? `source-${row[0]}` : undefined}>
                  {row.map((cell, j) => <td key={j}>{cellContent(cell)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    }
    case "bars": {
      const max = Math.max(...block.items.map(([, value]) => value));
      return (
        <figure>
          <figcaption>{withCitations(block.title)}</figcaption>
          {block.items.map(([name, value]) => (
            <div key={name} className="report-bar">
              <span>{name}</span>
              <span className="report-bar-track">
                <span style={{ width: `${max ? (value / max) * 100 : 0}%` }} />
              </span>
              <span>{value.toLocaleString("fr-FR")} {block.unit}</span>
            </div>
          ))}
        </figure>
      );
    }
    case "lines":
      return (
        <figure>
          <figcaption>{block.title}</figcaption>
          <WeeklyTrendChart
            counts={Object.fromEntries(block.labels.map((week, i) => [
              week, Object.fromEntries(Object.entries(block.series).map(([name, values]) => [name, values[i]])),
            ]))}
          />
        </figure>
      );
  }
}
