"use client";

// État partagé entre les 5 pages : configuration saisie, résultats et historique.
// Provisoire : l'état vit dans le navigateur tant que l'API ne sauvegarde pas les projets.
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { getAlerts, getResults, getSources, postCollect, splitList } from "./api";
import {
  EMPTY_SNAPSHOT,
  type AlertItem,
  type AlertLevel,
  type CollectResponse,
  type DashboardSource,
  type RunItem,
  type Snapshot,
  type SourcesInfo,
} from "./types";

const ALL_LEVELS: AlertLevel[] = ["baisse", "variation", "opportunite"];
const SEEN_KEY = "radar-alertes-lues";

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
  competitorsText: string;
  setCompetitorsText: (v: string) => void;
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
  /** Bilan de la dernière collecte : mots-clés trouvés, réglages ignorés. */
  lastCollect: Pick<CollectResponse, "keywords" | "keyword_matches" | "ignored_settings" | "sources"> | null;
  /** Sources réellement interrogées et réglages pris en charge par le pipeline. */
  sourcesInfo: SourcesInfo | null;

  // Alertes (écran Rapporter + badge de l'en-tête)
  dataSource: DashboardSource;
  setDataSource: (v: DashboardSource) => void;
  alertThreshold: number;
  setAlertThreshold: (v: number) => void;
  alertLevels: AlertLevel[];
  toggleAlertLevel: (l: AlertLevel) => void;
  alerts: AlertItem[];
  /** Semaine sur laquelle portent les alertes (dernière semaine terminée). */
  alertsWeek: string | null;
  alertsError: string;
  unreadAlerts: number;
  markAlertsRead: () => void;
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
  const [competitorsText, setCompetitorsText] = useState("");
  const [sourceTypes, setSourceTypes] = useState<string[]>(["rss", "html"]);
  const [customUrlType, setCustomUrlType] = useState<"html" | "rss">("html");
  const [urlsInput, setUrlsInput] = useState("");
  const [socialPlatforms, setSocialPlatforms] = useState<string[]>([]);

  const [snapshot, setSnapshot] = useState<Snapshot>(EMPTY_SNAPSHOT);
  const [runHistory, setRunHistory] = useState<RunItem[]>([]);
  const [isCollecting, setIsCollecting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [lastCollect, setLastCollect] = useState<VeilleState["lastCollect"]>(null);
  const [sourcesInfo, setSourcesInfo] = useState<SourcesInfo | null>(null);

  useEffect(() => {
    getResults()
      .then((data) => {
        setSnapshot(data);
        setErrorMsg("");
      })
      .catch(() => setErrorMsg(API_DOWN_MESSAGE));
    getSources()
      .then(setSourcesInfo)
      .catch(() => setSourcesInfo(null));
  }, []);

  const [dataSource, setDataSource] = useState<DashboardSource>("stockage");
  const [alertThreshold, setAlertThreshold] = useState(10);
  const [alertLevels, setAlertLevels] = useState<AlertLevel[]>(ALL_LEVELS);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [alertsWeek, setAlertsWeek] = useState<string | null>(null);
  const [alertsError, setAlertsError] = useState("");
  const [seenIds, setSeenIds] = useState<string[]>([]);

  useEffect(() => {
    try {
      setSeenIds(JSON.parse(localStorage.getItem(SEEN_KEY) || "[]"));
    } catch {
      setSeenIds([]);
    }
  }, []);

  // Recalcule les alertes quand les règles, la source ou les données changent.
  useEffect(() => {
    if (!alertLevels.length) {
      setAlerts([]);
      return;
    }
    let cancelled = false;
    getAlerts(dataSource, alertThreshold, alertLevels)
      .then((r) => {
        if (cancelled) return;
        setAlerts(r.alerts);
        setAlertsWeek(r.week);
        setAlertsError("");
      })
      .catch(() => !cancelled && setAlertsError("Alertes indisponibles : l'API ne répond pas."));
    return () => {
      cancelled = true;
    };
  }, [dataSource, alertThreshold, alertLevels, runHistory.length]);

  const unreadAlerts = alerts.filter((a) => !seenIds.includes(a.id)).length;
  const markAlertsRead = useCallback(() => {
    setSeenIds((prev) => {
      const next = Array.from(new Set([...prev, ...alerts.map((a) => a.id)]));
      localStorage.setItem(SEEN_KEY, JSON.stringify(next));
      return next;
    });
  }, [alerts]);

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
        competitors: splitList(competitorsText, ","),
        source_types: sourceTypes,
        custom_url_type: customUrlType,
        urls: urls.length ? urls : null,
        social_platforms: socialPlatforms.length ? socialPlatforms : null,
      });
      setSnapshot(data.snapshot);
      setRunHistory((prev) => [data.run, ...prev]);
      setLastCollect({
        keywords: data.keywords,
        keyword_matches: data.keyword_matches,
        ignored_settings: data.ignored_settings,
        sources: data.sources,
      });
    } catch {
      setErrorMsg("Erreur lors de la collecte. Vérifiez que l'API tourne sur le port 8000.");
    } finally {
      setIsCollecting(false);
    }
  }, [goal, theme, keywordsText, competitorsText, sourceTypes, customUrlType, urlsInput, socialPlatforms]);

  const value = useMemo<VeilleState>(
    () => ({
      project, setProject, searchQuery, setSearchQuery,
      darkMode, toggleDarkMode: () => setDarkMode((d) => !d),
      goal, setGoal, theme, setTheme, keywordsText, setKeywordsText,
      competitorsText, setCompetitorsText,
      sourceTypes, toggleSourceType: (t) => setSourceTypes((prev) => toggle(prev, t)),
      customUrlType, setCustomUrlType, urlsInput, setUrlsInput,
      socialPlatforms, toggleSocial: (p) => setSocialPlatforms((prev) => toggle(prev, p)),
      snapshot, runHistory, isCollecting, errorMsg, collect, lastCollect, sourcesInfo,
      dataSource, setDataSource, alertThreshold, setAlertThreshold,
      alertLevels, toggleAlertLevel: (l) => setAlertLevels((prev) => toggle(prev, l) as AlertLevel[]),
      alerts, alertsWeek, alertsError, unreadAlerts, markAlertsRead,
    }),
    [project, searchQuery, darkMode, goal, theme, keywordsText, competitorsText, sourceTypes, customUrlType,
     urlsInput, socialPlatforms, snapshot, runHistory, isCollecting, errorMsg, collect, lastCollect, sourcesInfo,
     dataSource, alertThreshold, alertLevels, alerts, alertsWeek, alertsError, unreadAlerts, markAlertsRead],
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
