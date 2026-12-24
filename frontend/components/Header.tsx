"use client";

import Link from "next/link";

import { useVeille } from "@/lib/veille-context";

const iconButton: React.CSSProperties = {
  width: 44,
  height: 44,
  borderRadius: 999,
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  cursor: "pointer",
};

/** En-tête Radar Marché : projet, recherche, alertes, mode sombre. */
export default function Header() {
  const { projects, projectId, selectProject, searchQuery, setSearchQuery, toggleDarkMode, unreadAlerts } = useVeille();

  return (
    <header style={{ background: "#FFFFFF", padding: "14px 32px", borderBottom: "1px solid #E7E3DA" }}>
      <div style={{ maxWidth: 1136, margin: "0 auto", display: "flex", flexWrap: "wrap", alignItems: "center", gap: 16 }}>
        <Link
          href="/projets"
          style={{ display: "flex", alignItems: "center", gap: 10, color: "#1F1B2E", textDecoration: "none", fontWeight: 700, fontSize: 19, letterSpacing: "-0.01em" }}
        >
          <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
            <rect width="32" height="32" rx="9" fill="#5B3FD6" />
            <path d="M8 21l5-6 4 3 7-9" fill="none" stroke="#FFFFFF" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          Radar Marché
        </Link>

        <span aria-hidden="true" style={{ width: 1, height: 28, background: "#E7E3DA" }} />

        <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, color: "#6B6578" }}>
          Projet
          <select
            value={projectId}
            onChange={(e) => selectProject(e.target.value)}
            style={{ maxWidth: 240, fontSize: 14, fontWeight: 600, padding: "8px 12px", border: "none", borderRadius: 8, background: "#F1EEFC", color: "#3A2399" }}
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </label>

        <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 8 }}>
          <input
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Produit, concurrent, mot-clé…"
            aria-label="Rechercher"
            style={{ width: 240, fontSize: 14, padding: "10px 14px", border: "1px solid #E7E3DA", borderRadius: 999, background: "#FBFAF7" }}
          />
          <Link href="/rapporter" aria-label={`Alertes : ${unreadAlerts} non lue(s)`} style={{ ...iconButton, position: "relative", color: "#1F1B2E" }}>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
              <path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z" />
              <path d="M10 20a2 2 0 0 0 4 0" />
            </svg>
            {unreadAlerts > 0 && (
            <span
              style={{
                position: "absolute", top: 4, right: 4, minWidth: 18, height: 18, borderRadius: 999,
                background: "#D9480F", color: "#FFFFFF", fontSize: 11, fontWeight: 700,
                display: "inline-flex", alignItems: "center", justifyContent: "center",
              }}
            >
              {unreadAlerts}
            </span>
            )}
          </Link>
          <button
            type="button"
            onClick={toggleDarkMode}
            aria-label="Basculer le mode sombre"
            style={{ ...iconButton, border: "1px solid #E7E3DA", background: "#FFFFFF" }}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#1F1B2E" strokeWidth="1.8" aria-hidden="true">
              <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" />
            </svg>
          </button>
        </div>
      </div>
    </header>
  );
}
