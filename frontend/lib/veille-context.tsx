"use client";

// État partagé entre les 5 pages : configuration saisie, résultats et historique.
// Provisoire : l'état vit dans le navigateur tant que l'API ne sauvegarde pas les projets.
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { getResults, postCollect, splitList } from "./api";
import { EMPTY_SNAPSHOT, type RunItem, type Snapshot } from "./types";

export const API_DOWN_MESSAGE =
  "Backend non connecté (lancez uvicorn src.presentation.api:app --reload sur le port 8000).";

type VeilleState = {
  project: string;
  setProject: (v: string) => void;
  searchQuery: string;
  setSearchQuery: (v: string) => void;
  darkMode: boolean;
  toggleDarkMode: () => void;

  goal: string;
  setGoal: (v: string) => void;
  theme: string;
  setTheme: (v: string) => void;
  keywordsText: string;
  setKeywordsText: (v: string) => void;
  sourceTypes: string[];
  toggleSourceType: (t: string) => void;
  customUrlType: "html" | "rss";
  setCustomUrlType: (v: "html" | "rss") => void;
  urlsInput: string;
  setUrlsInput: (v: string) => void;
  socialPlatforms: string[];
  toggleSocial: (p: string) => void;

  snapshot: Snapshot;
  runHistory: RunItem[];
  isCollecting: boolean;
  errorMsg: string;
  collect: () => Promise<void>;
};

const VeilleContext = createContext<VeilleState | null>(null);

function toggle(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}

export function VeilleProvider({ children }: { children: React.ReactNode }) {
  const [project, setProject] = useState("Électronique Maroc");
  const [searchQuery, setSearchQuery] = useState("");
  const [darkMode, setDarkMode] = useState(false);

  const [goal, setGoal] = useState("Surveiller les concurrents et trouver des opportunités");
  const [theme, setTheme] = useState("Stratégie de prix");
  const [keywordsText, setKeywordsText] = useState("AI, cloud, pricing, features");
  const [sourceTypes, setSourceTypes] = useState<string[]>(["rss", "html"]);
  const [customUrlType, setCustomUrlType] = useState<"html" | "rss">("html");
  const [urlsInput, setUrlsInput] = useState("");
  const [socialPlatforms, setSocialPlatforms] = useState<string[]>([]);

  const [snapshot, setSnapshot] = useState<Snapshot>(EMPTY_SNAPSHOT);
  const [runHistory, setRunHistory] = useState<RunItem[]>([]);
  const [isCollecting, setIsCollecting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    getResults()
      .then((data) => {
        setSnapshot(data);
        setErrorMsg("");
      })
      .catch(() => setErrorMsg(API_DOWN_MESSAGE));
  }, []);

  useEffect(() => {
    document.body.classList.toggle("dark", darkMode);
  }, [darkMode]);

  const collect = useCallback(async () => {
    const keywords = splitList(keywordsText, ",");
    const urls = splitList(urlsInput, "\n");
    if (!keywords.length || !sourceTypes.length) return;

    setIsCollecting(true);
    setErrorMsg("");
    try {
      const data = await postCollect({
        goal,
        theme,
        keywords,
        source_types: sourceTypes,
        custom_url_type: customUrlType,
        urls: urls.length ? urls : null,
        social_platforms: socialPlatforms.length ? socialPlatforms : null,
      });
      setSnapshot(data.snapshot);
      setRunHistory((prev) => [data.run, ...prev]);
    } catch {
      setErrorMsg("Erreur lors de la collecte. Vérifiez que l'API tourne sur le port 8000.");
    } finally {
      setIsCollecting(false);
    }
  }, [goal, theme, keywordsText, sourceTypes, customUrlType, urlsInput, socialPlatforms]);

  const value = useMemo<VeilleState>(
    () => ({
      project, setProject, searchQuery, setSearchQuery,
      darkMode, toggleDarkMode: () => setDarkMode((d) => !d),
      goal, setGoal, theme, setTheme, keywordsText, setKeywordsText,
      sourceTypes, toggleSourceType: (t) => setSourceTypes((prev) => toggle(prev, t)),
      customUrlType, setCustomUrlType, urlsInput, setUrlsInput,
      socialPlatforms, toggleSocial: (p) => setSocialPlatforms((prev) => toggle(prev, p)),
      snapshot, runHistory, isCollecting, errorMsg, collect,
    }),
    [project, searchQuery, darkMode, goal, theme, keywordsText, sourceTypes, customUrlType,
     urlsInput, socialPlatforms, snapshot, runHistory, isCollecting, errorMsg, collect],
  );

  return <VeilleContext.Provider value={value}>{children}</VeilleContext.Provider>;
}

export function useVeille(): VeilleState {
  const ctx = useContext(VeilleContext);
  if (!ctx) throw new Error("useVeille doit être utilisé dans <VeilleProvider>");
  return ctx;
}

/** Documents filtrés par la recherche de l'en-tête. */
export function useFilteredDocs() {
  const { snapshot, searchQuery } = useVeille();
  const q = searchQuery.trim().toLowerCase();
  if (!q) return snapshot.documents;
  return snapshot.documents.filter(
    (d) =>
      d.title.toLowerCase().includes(q) ||
      d.source.toLowerCase().includes(q) ||
      d.content.toLowerCase().includes(q),
  );
}
