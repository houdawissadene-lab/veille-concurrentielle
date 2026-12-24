
import { redirect } from "next/navigation";

// L'écran principal de la maquette est « Collecter ».
export default function HomePage() {
  redirect("/collecter");
=======
"use client";

import { useEffect, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type DocItem = {
  title: string;
  source: string;
  url: string;
  keywords: string[];
  content: string;
};

type RunItem = {
  id: string;
  started_at: string;
  duration: string;
  status: string;
  saved: number;
  rejected: number;
};

type Snapshot = {
  raw_count: number;
  clean_count: number;
  rejected_count: number;
  validity_rate: number;
  trends: Record<string, number>;
  documents: DocItem[];
};

export default function HomePage() {
  const [activeStep, setActiveStep] = useState<number>(3);
  const [project, setProject] = useState<string>("Électronique Maroc");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [darkMode, setDarkMode] = useState<boolean>(false);

  // Configuration (étape 2)
  const [goal, setGoal] = useState<string>("Surveiller les concurrents et trouver des opportunités");
  const [theme, setTheme] = useState<string>("Stratégie de prix");
  const [keywordsText, setKeywordsText] = useState<string>("AI, cloud, pricing, features");
  const [sourceTypes, setSourceTypes] = useState<string[]>(["rss", "html"]);
  const [customUrlType, setCustomUrlType] = useState<"html" | "rss">("html");
  const [urlsInput, setUrlsInput] = useState<string>("");
  const [socialPlatforms, setSocialPlatforms] = useState<string[]>([]);

  // Backend state
  const [snapshot, setSnapshot] = useState<Snapshot>({
    raw_count: 0,
    clean_count: 0,
    rejected_count: 0,
    validity_rate: 100,
    trends: {},
    documents: [],
  });
  const [runHistory, setRunHistory] = useState<RunItem[]>([]);
  const [isCollecting, setIsCollecting] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string>("");

  const fetchResults = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/results`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data: Snapshot = await res.json();
      setSnapshot(data);
      setErrorMsg("");
    } catch {
      setErrorMsg("Backend non connecté (lancez uvicorn src.api:app --reload sur le port 8000).");
    }
  };

  useEffect(() => {
    fetchResults();
  }, []);

  useEffect(() => {
    document.body.classList.toggle("dark", darkMode);
  }, [darkMode]);

  const handleCollect = async () => {
    const keywords = keywordsText
      .split(",")
      .map((k) => k.trim())
      .filter(Boolean);
    const urls = urlsInput
      .split("\n")
      .map((u) => u.trim())
      .filter(Boolean);

    if (!keywords.length || !sourceTypes.length) return;

    setIsCollecting(true);
    setErrorMsg("");
    try {
      const res = await fetch(`${API_BASE}/api/collect`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          goal,
          theme,
          keywords,
          source_types: sourceTypes,
          custom_url_type: customUrlType,
          urls: urls.length ? urls : null,
          social_platforms: socialPlatforms.length ? socialPlatforms : null,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setSnapshot(data.snapshot);
      setRunHistory((prev) => [data.run, ...prev]);
    } catch {
      setErrorMsg("Erreur lors de la collecte. Vérifiez que le backend FastAPI tourne sur http://localhost:8000.");
    } finally {
      setIsCollecting(false);
    }
  };

  const toggleSourceType = (type: string) => {
    setSourceTypes((prev) =>
      prev.includes(type) ? prev.filter((t) => t !== type) : [...prev, type]
    );
  };

  const toggleSocial = (plat: string) => {
    setSocialPlatforms((prev) =>
      prev.includes(plat) ? prev.filter((p) => p !== plat) : [...prev, plat]
    );
  };

  const filteredDocs = snapshot.documents.filter((d) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      d.title.toLowerCase().includes(q) ||
      d.source.toLowerCase().includes(q) ||
      d.content.toLowerCase().includes(q)
    );
  });

  const navSteps = [
    { id: 1, label: "Projets" },
    { id: 2, label: "Configurer" },
    { id: 3, label: "Collecter" },
    { id: 4, label: "Analyser" },
    { id: 5, label: "Rapporter" },
  ];

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      {/* Header */}
      <header style={{ background: "#FFFFFF", padding: "14px 32px", borderBottom: "1px solid #E7E3DA" }}>
        <div style={{ maxWidth: 1136, margin: "0 auto", display: "flex", flexWrap: "wrap", alignItems: "center", gap: 16 }}>
          <button
            type="button"
            onClick={() => setActiveStep(1)}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              background: "none",
              border: "none",
              cursor: "pointer",
              color: "#1F1B2E",
              fontWeight: 700,
              fontSize: 19,
              letterSpacing: "-0.01em",
            }}
          >
            <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
              <rect width="32" height="32" rx="9" fill="#5B3FD6" />
              <path d="M8 21l5-6 4 3 7-9" fill="none" stroke="#FFFFFF" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            Radar Marché
          </button>

          <span aria-hidden="true" style={{ width: 1, height: 28, background: "#E7E3DA" }} />

          <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, color: "#6B6578" }}>
            Projet
            <select
              value={project}
              onChange={(e) => setProject(e.target.value)}
              style={{
                fontSize: 14,
                fontWeight: 600,
                padding: "8px 12px",
                border: "none",
                borderRadius: 8,
                background: "#F1EEFC",
                color: "#3A2399",
              }}
            >
              <option>Électronique Maroc</option>
              <option>Hôtels Marrakech</option>
              <option>Offres d&apos;emploi data</option>
            </select>
          </label>

          <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 8 }}>
            <input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Produit, concurrent, mot-clé…"
              style={{
                width: 240,
                fontSize: 14,
                padding: "10px 14px",
                border: "1px solid #E7E3DA",
                borderRadius: 999,
                background: "#FBFAF7",
              }}
            />
            <button
              type="button"
              onClick={() => setActiveStep(5)}
              aria-label="Alertes"
              style={{
                position: "relative",
                width: 44,
                height: 44,
                borderRadius: 999,
                border: "none",
                background: "transparent",
                display: "inline-flex",
                alignItems: "center",
                justifyContent: "center",
                color: "#1F1B2E",
                cursor: "pointer",
              }}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                <path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z" />
                <path d="M10 20a2 2 0 0 0 4 0" />
              </svg>
              <span
                style={{
                  position: "absolute",
                  top: 4,
                  right: 4,
                  minWidth: 18,
                  height: 18,
                  borderRadius: 999,
                  background: "#D9480F",
                  color: "#FFFFFF",
                  fontSize: 11,
                  fontWeight: 700,
                  display: "inline-flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                {snapshot.rejected_count}
              </span>
            </button>
            <button
              type="button"
              onClick={() => setDarkMode((d) => !d)}
              aria-label="Basculer le mode sombre"
              style={{
                width: 44,
                height: 44,
                borderRadius: 999,
                border: "1px solid #E7E3DA",
                background: "#FFFFFF",
                display: "inline-flex",
                alignItems: "center",
                justifyContent: "center",
                cursor: "pointer",
              }}
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#1F1B2E" strokeWidth="1.8" aria-hidden="true">
                <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" />
              </svg>
            </button>
          </div>
        </div>
      </header>

      {/* Navigation 5 étapes */}
      <nav aria-label="Parcours de veille" style={{ background: "#FFFFFF", borderBottom: "1px solid #E7E3DA", padding: "12px 32px" }}>
        <ol style={{ listStyle: "none", margin: "0 auto", padding: 0, maxWidth: 1136, display: "flex", flexWrap: "wrap", alignItems: "center", gap: 6 }}>
          {navSteps.map((s, idx) => {
            const isCurrent = activeStep === s.id;
            const isDone = s.id < activeStep;
            return (
              <li key={s.id} style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <button
                  type="button"
                  onClick={() => setActiveStep(s.id)}
                  style={{
                    background: isCurrent ? "#1F1B2E" : "transparent",
                    color: isCurrent ? "#FFFFFF" : isDone ? "#1F1B2E" : "#6B6578",
                    fontWeight: isCurrent ? 600 : 400,
                    border: "none",
                    cursor: "pointer",
                    fontSize: 14,
                    padding: "9px 16px 9px 9px",
                    borderRadius: 999,
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 10,
                    minHeight: 44,
                  }}
                >
                  <span
                    style={{
                      background: isCurrent ? "#FFFFFF" : isDone ? "#E2DBFA" : "transparent",
                      color: isCurrent ? "#1F1B2E" : isDone ? "#3A2399" : "#6B6578",
                      border: !isCurrent && !isDone ? "1px solid #CFC9DA" : "none",
                      width: 26,
                      height: 26,
                      borderRadius: 999,
                      display: "inline-flex",
                      alignItems: "center",
                      justifyContent: "center",
                      fontSize: 12,
                      fontWeight: 700,
                    }}
                  >
                    {s.id}
                  </span>
                  {s.label}
                </button>
                {idx < navSteps.length - 1 && (
                  <span aria-hidden="true" style={{ width: 28, height: 1, background: "#CFC9DA" }} />
                )}
              </li>
            );
          })}
        </ol>
      </nav>

      {/* Main */}
      <main style={{ maxWidth: 1200, width: "100%", margin: "0 auto", padding: "32px 32px 56px", display: "flex", flexDirection: "column", gap: 20 }}>
        {errorMsg && (
          <div style={{ background: "#FEE2E2", color: "#991B1B", padding: "12px 16px", borderRadius: 8, fontSize: 13 }}>
            {errorMsg}
          </div>
        )}

        {/* ÉTAPE 1 : Projets */}
        {activeStep === 1 && (
          <section style={{ background: "#FFFFFF", border: "1px solid #E7E3DA", borderRadius: 12, padding: 24, display: "flex", flexDirection: "column", gap: 16 }}>
            <h1 style={{ margin: 0, fontSize: 22 }}>Projets — {project}</h1>
            <p style={{ fontSize: 14, color: "#5E5870" }}>
              <strong>Objectif :</strong> {goal} · <strong>Thème :</strong> {theme}
            </p>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 12 }}>
              <div style={{ border: "1px solid #E7E3DA", borderRadius: 10, padding: 14 }}>
                <div style={{ fontSize: 12, color: "#5E5870" }}>Documents bruts</div>
                <div style={{ fontSize: 20, fontWeight: 700, marginTop: 4 }}>{snapshot.raw_count}</div>
              </div>
              <div style={{ border: "1px solid #E7E3DA", borderRadius: 10, padding: 14 }}>
                <div style={{ fontSize: 12, color: "#5E5870" }}>Documents valides</div>
                <div style={{ fontSize: 20, fontWeight: 700, marginTop: 4 }}>{snapshot.clean_count}</div>
              </div>
              <div style={{ border: "1px solid #E7E3DA", borderRadius: 10, padding: 14 }}>
                <div style={{ fontSize: 12, color: "#5E5870" }}>Exécutions</div>
                <div style={{ fontSize: 20, fontWeight: 700, marginTop: 4 }}>{runHistory.length}</div>
              </div>
            </div>
          </section>
        )}

        {/* ÉTAPE 2 : Configurer */}
        {activeStep === 2 && (
          <section style={{ background: "#FFFFFF", border: "1px solid #E7E3DA", borderRadius: 12, padding: 24, display: "flex", flexDirection: "column", gap: 16 }}>
            <h1 style={{ margin: 0, fontSize: 22 }}>Configurer la veille</h1>
            <label style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 13 }}>
              Objectif
              <input value={goal} onChange={(e) => setGoal(e.target.value)} style={{ padding: "10px 12px", border: "1px solid #E7E3DA", borderRadius: 8 }} />
            </label>
            <label style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 13 }}>
              Thème de recherche
              <select value={theme} onChange={(e) => setTheme(e.target.value)} style={{ padding: "10px 12px", border: "1px solid #E7E3DA", borderRadius: 8 }}>
                <option>Innovation produit</option>
                <option>Stratégie de prix</option>
                <option>Tendances du marché</option>
              </select>
            </label>
            <label style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 13 }}>
              Mots-clés (séparés par des virgules)
              <input value={keywordsText} onChange={(e) => setKeywordsText(e.target.value)} style={{ padding: "10px 12px", border: "1px solid #E7E3DA", borderRadius: 8 }} />
            </label>
            <div style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 13 }}>
              <span>Types de sources à activer</span>
              <div style={{ display: "flex", gap: 16 }}>
                {["rss", "html", "social_api"].map((t) => (
                  <label key={t} style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <input type="checkbox" checked={sourceTypes.includes(t)} onChange={() => toggleSourceType(t)} />
                    {t}
                  </label>
                ))}
              </div>
            </div>
            {sourceTypes.includes("social_api") && (
              <div style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 13 }}>
                <span>APIs réseaux sociaux</span>
                <div style={{ display: "flex", gap: 16 }}>
                  {["Reddit", "Mastodon", "Bluesky"].map((p) => (
                    <label key={p} style={{ display: "flex", alignItems: "center", gap: 6 }}>
                      <input type="checkbox" checked={socialPlatforms.includes(p)} onChange={() => toggleSocial(p)} />
                      {p}
                    </label>
                  ))}
                </div>
              </div>
            )}
            <div style={{ display: "flex", gap: 16, fontSize: 13 }}>
              <span>Type des URLs personnalisées :</span>
              <label style={{ display: "flex", alignItems: "center", gap: 4 }}>
                <input type="radio" checked={customUrlType === "html"} onChange={() => setCustomUrlType("html")} /> html
              </label>
              <label style={{ display: "flex", alignItems: "center", gap: 4 }}>
                <input type="radio" checked={customUrlType === "rss"} onChange={() => setCustomUrlType("rss")} /> rss
              </label>
            </div>
            <label style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 13 }}>
              URLs personnalisées (une par ligne, optionnel)
              <textarea rows={3} value={urlsInput} onChange={(e) => setUrlsInput(e.target.value)} style={{ padding: "10px 12px", border: "1px solid #E7E3DA", borderRadius: 8 }} />
            </label>
            <div>
              <button
                type="button"
                onClick={() => setActiveStep(3)}
                style={{ padding: "12px 18px", borderRadius: 8, border: "none", background: "#5B3FD6", color: "#FFFFFF", fontWeight: 600, cursor: "pointer" }}
              >
                Aller à la collecte →
              </button>
            </div>
          </section>
        )}

        {/* ÉTAPE 3 : Collecter et qualité des données (maquette principale) */}
        {activeStep === 3 && (
          <>
            <section style={{ background: "#FFFFFF", border: "1px solid #E7E3DA", borderRadius: 12, padding: 24, display: "flex", flexDirection: "column", gap: 16 }}>
              <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "flex-start", gap: 16 }}>
                <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                  <h1 style={{ margin: 0, fontSize: 22 }}>Lancer une collecte</h1>
                  <span style={{ fontSize: 13, color: "#5E5870" }}>
                    Le pipeline enchaîne : exploration, extraction, nettoyage, stockage, analyses et alertes.
                  </span>
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
                  <button
                    type="button"
                    onClick={handleCollect}
                    disabled={isCollecting}
                    style={{
                      fontSize: 14,
                      padding: "12px 18px",
                      borderRadius: 8,
                      border: "none",
                      background: isCollecting ? "#9484E8" : "#5B3FD6",
                      color: "#FFFFFF",
                      fontWeight: 600,
                      minHeight: 44,
                      cursor: isCollecting ? "wait" : "pointer",
                    }}
                  >
                    {isCollecting ? "Collecte en cours…" : "Collecter maintenant"}
                  </button>
                </div>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 12 }}>
                <div style={{ border: "1px solid #E7E3DA", borderRadius: 10, padding: 14 }}>
                  <div style={{ fontSize: 12, color: "#5E5870" }}>Thème actif</div>
                  <div style={{ fontSize: 18, fontWeight: 700, marginTop: 4 }}>{theme}</div>
                </div>
                <div style={{ border: "1px solid #E7E3DA", borderRadius: 10, padding: 14 }}>
                  <div style={{ fontSize: 12, color: "#5E5870" }}>Pages / bruts</div>
                  <div style={{ fontSize: 18, fontWeight: 700, marginTop: 4 }}>{snapshot.raw_count}</div>
                </div>
                <div style={{ border: "1px solid #E7E3DA", borderRadius: 10, padding: 14 }}>
                  <div style={{ fontSize: 12, color: "#5E5870" }}>Enregistrements extraits</div>
                  <div style={{ fontSize: 18, fontWeight: 700, marginTop: 4 }}>{snapshot.clean_count}</div>
                </div>
                <div style={{ border: "1px solid #E7E3DA", borderRadius: 10, padding: 14 }}>
                  <div style={{ fontSize: 12, color: "#5E5870" }}>Rejetés</div>
                  <div style={{ fontSize: 18, fontWeight: 700, marginTop: 4, color: "#C2410C" }}>{snapshot.rejected_count}</div>
                </div>
              </div>

              {/* Stepper 6 étapes */}
              <div style={{ border: "1px solid #E7E3DA", borderRadius: 10, padding: 16, display: "flex", flexDirection: "column", gap: 12 }}>
                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8, fontSize: 13 }}>
                  <span style={{ fontWeight: 600 }}>
                    {isCollecting ? "Collecte en cours" : snapshot.clean_count > 0 ? "Pipeline prêt / terminé" : "En attente de collecte"}
                  </span>
                  <span style={{ color: "#5E5870" }}>Sources : {sourceTypes.join(", ")}</span>
                </div>
                <div style={{ position: "relative" }}>
                  <ol style={{ position: "relative", listStyle: "none", margin: 0, padding: 0, display: "grid", gridTemplateColumns: "repeat(6, minmax(0, 1fr))", gap: 8 }}>
                    {[
                      { title: "Exploration", sub: `${sourceTypes.length} types` },
                      { title: "Extraction", sub: `${snapshot.raw_count} bruts` },
                      { title: "Nettoyage", sub: `${snapshot.clean_count} valides` },
                      { title: "Stockage", sub: "SQLite OK" },
                      { title: "Analyses", sub: `${Object.keys(snapshot.trends).length} mots-clés` },
                      { title: "Alertes", sub: "Prêt" },
                    ].map((st, idx) => {
                      const done = snapshot.clean_count > 0 && !isCollecting;
                      return (
                        <li key={st.title} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 6, textAlign: "center" }}>
                          <span
                            style={{
                              width: 28,
                              height: 28,
                              borderRadius: 999,
                              background: done ? "#16A34A" : isCollecting && idx === 1 ? "#5B3FD6" : "transparent",
                              border: !done && !(isCollecting && idx === 1) ? "1px solid #CBD5E1" : "none",
                              color: done || (isCollecting && idx === 1) ? "#FFFFFF" : "#64748B",
                              display: "inline-flex",
                              alignItems: "center",
                              justifyContent: "center",
                              fontSize: 13,
                            }}
                          >
                            {done ? "✓" : idx + 1}
                          </span>
                          <span style={{ fontSize: 13, fontWeight: 600, color: "#1F1B2E" }}>{st.title}</span>
                          <span style={{ fontSize: 11, color: "#64748B" }}>{st.sub}</span>
                        </li>
                      );
                    })}
                  </ol>
                </div>
              </div>

              <h2 style={{ margin: "8px 0 0", fontSize: 16 }}>Historique des exécutions</h2>
              <div style={{ overflowX: "auto" }}>
                <table className="t">
                  <thead>
                    <tr>
                      <th scope="col" style={{ width: "26%" }}>Exécution</th>
                      <th scope="col" style={{ width: "20%" }}>Début</th>
                      <th scope="col" style={{ width: "14%" }}>Durée</th>
                      <th scope="col" style={{ width: "14%" }}>Statut</th>
                      <th scope="col" style={{ width: "13%" }}>Enregistrés</th>
                      <th scope="col" style={{ width: "13%" }}>Rejetés</th>
                    </tr>
                  </thead>
                  <tbody>
                    {runHistory.length === 0 ? (
                      <tr>
                        <td colSpan={6} style={{ color: "#64748B", textAlign: "center" }}>
                          Aucune exécution lancée dans cette session. Cliquez sur « Collecter maintenant ».
                        </td>
                      </tr>
                    ) : (
                      runHistory.map((r) => (
                        <tr key={r.id}>
                          <td style={{ fontFamily: "ui-monospace, monospace", fontSize: 12 }}>{r.id}</td>
                          <td>{r.started_at}</td>
                          <td>{r.duration}</td>
                          <td>
                            <span style={{ background: "#DCFCE7", color: "#166534", borderRadius: 999, padding: "2px 10px", fontSize: 12 }}>
                              {r.status}
                            </span>
                          </td>
                          <td>{r.saved}</td>
                          <td>{r.rejected}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </section>

            {/* Qualité des données */}
            <section id="qualite" style={{ background: "#FFFFFF", border: "1px solid #E7E3DA", borderRadius: 12, padding: 24, display: "flex", flexDirection: "column", gap: 16 }}>
              <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                <h2 style={{ margin: 0, fontSize: 22 }}>Qualité des données</h2>
                <span style={{ fontSize: 13, color: "#5E5870" }}>
                  Chaque rejet garde sa raison ; on peut corriger la configuration et relancer.
                </span>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 12 }}>
                <div style={{ border: "1px solid #E7E3DA", borderRadius: 10, padding: 14 }}>
                  <div style={{ fontSize: 12, color: "#5E5870" }}>Taux de validité</div>
                  <div style={{ fontSize: 22, fontWeight: 700, marginTop: 4, color: "#15803D" }}>{snapshot.validity_rate} %</div>
                </div>
                <div style={{ border: "1px solid #E7E3DA", borderRadius: 10, padding: 14 }}>
                  <div style={{ fontSize: 12, color: "#5E5870" }}>Doublons / filtrés</div>
                  <div style={{ fontSize: 22, fontWeight: 700, marginTop: 4 }}>{snapshot.rejected_count}</div>
                </div>
                <div style={{ border: "1px solid #E7E3DA", borderRadius: 10, padding: 14 }}>
                  <div style={{ fontSize: 12, color: "#5E5870" }}>Documents valides</div>
                  <div style={{ fontSize: 22, fontWeight: 700, marginTop: 4 }}>{snapshot.clean_count}</div>
                </div>
              </div>
            </section>
          </>
        )}

        {/* ÉTAPE 4 : Analyser */}
        {activeStep === 4 && (
          <section style={{ background: "#FFFFFF", border: "1px solid #E7E3DA", borderRadius: 12, padding: 24, display: "flex", flexDirection: "column", gap: 16 }}>
            <h1 style={{ margin: 0, fontSize: 22 }}>Analyser — Tendances & Documents</h1>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
              {Object.entries(snapshot.trends).map(([kw, count]) => (
                <span key={kw} style={{ background: "#F1EEFC", color: "#3A2399", padding: "6px 12px", borderRadius: 999, fontSize: 13, fontWeight: 600 }}>
                  {kw} : {count}
                </span>
              ))}
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {filteredDocs.map((d) => (
                <div key={d.url} style={{ border: "1px solid #E7E3DA", borderRadius: 10, padding: 14 }}>
                  <div style={{ fontWeight: 700 }}>{d.title} <span style={{ fontWeight: 400, color: "#5E5870", fontSize: 13 }}>({d.source})</span></div>
                  <div style={{ fontSize: 12, color: "#4C2FC0", marginTop: 2 }}>{d.url}</div>
                  {d.keywords.length > 0 && (
                    <div style={{ fontSize: 12, color: "#5E5870", marginTop: 4 }}>Mots-clés : {d.keywords.join(", ")}</div>
                  )}
                  <p style={{ fontSize: 13, marginTop: 8 }}>{d.content}</p>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* ÉTAPE 5 : Rapporter */}
        {activeStep === 5 && (
          <section style={{ background: "#FFFFFF", border: "1px solid #E7E3DA", borderRadius: 12, padding: 24, display: "flex", flexDirection: "column", gap: 16 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h1 style={{ margin: 0, fontSize: 22 }}>Rapporter & Export CSV</h1>
              <a
                href={`${API_BASE}/api/export/csv`}
                style={{
                  padding: "10px 16px",
                  borderRadius: 8,
                  background: "#5B3FD6",
                  color: "#FFFFFF",
                  textDecoration: "none",
                  fontWeight: 600,
                  fontSize: 14,
                }}
              >
                Télécharger CSV
              </a>
            </div>
            <table className="t">
              <thead>
                <tr>
                  <th>Titre</th>
                  <th>Source</th>
                  <th>Mots-clés</th>
                </tr>
              </thead>
              <tbody>
                {filteredDocs.map((d) => (
                  <tr key={d.url}>
                    <td>{d.title}</td>
                    <td>{d.source}</td>
                    <td>{d.keywords.join(", ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}
      </main>
    </div>
  );
}
