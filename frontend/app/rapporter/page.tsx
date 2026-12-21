"use client";

import Card from "@/components/Card";
import { csvExportUrl } from "@/lib/api";
import { useFilteredDocs } from "@/lib/veille-context";

export default function RapporterPage() {
  const docs = useFilteredDocs();
  return (
    <Card>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h1>Rapporter & Export CSV</h1>
        <a href={csvExportUrl} className="btn-primary">
          Télécharger CSV
        </a>
      </div>
      <table className="t">
        <thead>
          <tr>
            <th scope="col">Titre</th>
            <th scope="col">Source</th>
            <th scope="col">Mots-clés</th>
          </tr>
        </thead>
        <tbody>
          {docs.map((d) => (
            <tr key={d.url || d.title}>
              <td>{d.title}</td>
              <td>{d.source}</td>
              <td>{d.keywords.join(", ")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}
