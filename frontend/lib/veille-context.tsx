"use client";

// État partagé entre les 5 pages : configuration saisie, résultats et historique.
// Les projets (réglages, historique, documents) sont enregistrés par l'API.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";

import {
  ApiError, getAlerts, getProjects, getResults, getSources, postCollect, postFromTemplate, postProject, postReplay, putProject, removeProject,
  splitList,
} from "./api";
import { currentRunId, stepLock, type Lock } from "./steps";
import {
  EMPTY_SNAPSHOT,
  type AlertItem,
  type AlertLevel,
  type CollectResponse,
  type DashboardSource,
  type ProjectApi,
  type ProjectBody,
  type RunItem,
  type SearchDomain,
  type Snapshot,
  type SourcesInfo,
  type Terms,
} from "./types";

const ALL_LEVELS: AlertLevel[] = ["baisse", "variation", "opportunite"];
const SEEN_KEY = "radar-alertes-lues";
const ACTIVE_KEY = "radar-projet-actif";
const ANALYSED_KEY = "radar-analyses-vues";
const SAVE_DELAY_MS = 600;

/** Projet tel que saisi à l'écran : les listes restent en texte pendant la frappe. */
export type Project = {
  id: string;
  name: string;
  goal: string;
  theme: string;
  keywordsText: string;
  competitorsText: string;
  sourceTypes: string[];
  customUrlType: "html" | "rss";
  urlsInput: string;
  socialPlatforms: string[];
  domains: SearchDomain[];
  geography: Terms;
  periodDays: number;
  country: string;
  runs: RunItem[];
  documentCount: number;
};

type ProjectPatch = Partial<Omit<Project, "id" | "runs" | "documentCount">>;

function fromApi(p: ProjectApi): Project {
  return {
    id: p.id, name: p.name, goal: p.goal, theme: p.theme,
    keywordsText: p.keywords.join(", "), competitorsText: p.competitors.join(", "),
    sourceTypes: p.source_types, customUrlType: p.custom_url_type, urlsInput: p.urls.join("\n"),
    socialPlatforms: p.social_platforms, domains: p.domains, geography: p.geography, periodDays: p.period_days, country: p.country, runs: p.runs, documentCount: p.document_count ?? 0,
  };
}

function toBody(p: Project): ProjectBody {
  return {
    name: p.name, goal: p.goal, theme: p.theme,
    keywords: splitList(p.keywordsText, ","), competitors: splitList(p.competitorsText, ","),
    source_types: p.sourceTypes, custom_url_type: p.customUrlType, urls: splitList(p.urlsInput, "\n"),
    social_platforms: p.socialPlatforms, domains: p.domains, geography: p.geography, period_days: p.periodDays, country: p.country,
  };
}

const DEFAULT_GOAL = "Surveiller les concurrents et trouver des opportunités";
const DEFAULT_THEME = "Stratégie de prix";
const NO_RUNS: RunItem[] = [];

export const API_DOWN_MESSAGE =
  "Backend non connecté (lancez uvicorn src.presentation.api:app --reload sur le port 8000).";

type VeilleState = {
  projects: Project[];
  /** Projet actif ; vide tant que l'API n'a pas répondu. */
  projectId: string;
  project: string;
  selectProject: (id: string) => void;
  /** Ces quatre actions lèvent une ApiError avec un message lisible en cas de refus. */
  createProject: (name: string, keywordsText: string, competitorsText: string) => Promise<void>;
  createFromTemplate: (templateId: string) => Promise<void>;
  renameProject: (id: string, name: string) => Promise<void>;
  deleteProject: (id: string) => Promise<void>;
  /** Change après chaque collecte : sert à recharger les écrans. */
  dataVersion: number;
  /** Ce qui bloque une étape du parcours, ou null si elle est ouverte. */
  lockOf: (step: number) => Lock | null;
  /** À appeler quand l'analyse de la dernière collecte est affichée : ouvre l'étape Rapporter. */
  markAnalysed: () => void;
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
  domains: SearchDomain[];
  setDomains: (v: SearchDomain[]) => void;
  geography: Terms;
  setGeography: (v: Terms) => void;
  periodDays: number;
  setPeriodDays: (v: number) => void;
  country: string;
  setCountry: (v: string) => void;

  snapshot: Snapshot;
  runHistory: RunItem[];
  isCollecting: boolean;
  errorMsg: string;
  collect: () => Promise<void>;
  /** Relance exactement les recherches d'une collecte passée. */
  replay: (runId: string) => Promise<void>;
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
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [darkMode, setDarkMode] = useState(false);
  const [dataVersion, setDataVersion] = useState(0);

  // Toujours à jour, même dans une fonction lancée avant un changement de projet.
  const activeIdRef = useRef("");
  activeIdRef.current = projectId;
  const projectsRef = useRef<Project[]>([]);
  projectsRef.current = projects;
  const unsaved = useRef(new Set<string>());

  const active = projects.find((p) => p.id === projectId);

  /** Projet → dernière collecte dont l'analyse a été consultée. */
  const [analysed, setAnalysed] = useState<Record<string, string>>({});
  useEffect(() => {
    try {
      setAnalysed(JSON.parse(localStorage.getItem(ANALYSED_KEY) ?? "{}"));
    } catch {
      /* valeur illisible : on repart de zéro */
    }
  }, []);
  const lockOf = useCallback(
    (step: number) => (active ? stepLock(step, active, analysed[active.id]) : null),
    [active, analysed],
  );
  const runId = active ? currentRunId(active) : null;
  const markAnalysed = useCallback(() => {
    if (!projectId || !runId) return;
    setAnalysed((prev) => {
      if (prev[projectId] === runId) return prev;
      const next = { ...prev, [projectId]: runId };
      localStorage.setItem(ANALYSED_KEY, JSON.stringify(next));
      return next;
    });
  }, [projectId, runId]);

  const [snapshot, setSnapshot] = useState<Snapshot>(EMPTY_SNAPSHOT);
  const runHistory = active?.runs ?? NO_RUNS;
  const [isCollecting, setIsCollecting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [lastCollects, setLastCollects] = useState<Record<string, VeilleState["lastCollect"]>>({});
  const lastCollect = lastCollects[projectId] ?? null;
  const [sourcesInfo, setSourcesInfo] = useState<SourcesInfo | null>(null);

  useEffect(() => {
    getProjects()
      .then((list) => {
        setProjects(list.map(fromApi));
        const saved = localStorage.getItem(ACTIVE_KEY);
        setProjectId(list.some((p) => p.id === saved) ? saved! : list[0].id);
        setErrorMsg("");
      })
      .catch(() => setErrorMsg(API_DOWN_MESSAGE));
    getSources()
      .then(setSourcesInfo)
      .catch(() => setSourcesInfo(null));
  }, []);

  // Charge les documents du projet actif, sans jamais montrer ceux d'un autre.
  useEffect(() => {
    if (!projectId) return;
    localStorage.setItem(ACTIVE_KEY, projectId);
    setSnapshot(EMPTY_SNAPSHOT);
  }, [projectId]);
  useEffect(() => {
    if (!projectId) return;
    let cancelled = false;
    getResults(projectId)
      .then((data) => !cancelled && setSnapshot(data))
      .catch(() => !cancelled && setErrorMsg(API_DOWN_MESSAGE));
    return () => {
      cancelled = true;
    };
  }, [projectId, dataVersion]);

  // Enregistre les réglages modifiés peu après la dernière frappe.
  useEffect(() => {
    if (!unsaved.current.size) return;
    const timer = setTimeout(() => {
      const ids = Array.from(unsaved.current);
      unsaved.current.clear();
      ids.forEach((id) => {
        const p = projectsRef.current.find((x) => x.id === id);
        if (p) {
          putProject(id, toBody(p)).then(
            (saved) => {
              setProjects((prev) =>
                prev.map((x) => (x.id === id ? { ...x, documentCount: saved.document_count ?? x.documentCount } : x)),
              );
              // Les documents affichés dépendent des mots-clés et des concurrents du projet.
              setDataVersion((v) => v + 1);
            },
            () => {
              unsaved.current.add(id);
              setErrorMsg("Les réglages du projet n'ont pas pu être enregistrés. Vérifiez que l'API tourne.");
            },
          );
        }
      });
    }, SAVE_DELAY_MS);
    return () => clearTimeout(timer);
  }, [projects]);

  const update = useCallback((patch: ProjectPatch | ((p: Project) => ProjectPatch)) => {
    const id = activeIdRef.current;
    if (!id) return;
    unsaved.current.add(id);
    setProjects((prev) =>
      prev.map((p) => (p.id === id ? { ...p, ...(typeof patch === "function" ? patch(p) : patch) } : p)),
    );
  }, []);

  const createProject = useCallback(async (name: string, keywordsText: string, competitorsText: string) => {
    const created = await postProject({
      name, goal: DEFAULT_GOAL, theme: DEFAULT_THEME,
      keywords: splitList(keywordsText, ","), competitors: splitList(competitorsText, ","),
      source_types: ["rss", "html"], custom_url_type: "html", urls: [], social_platforms: [],
      domains: [], geography: {}, period_days: 90, country: "MA",
    });
    setProjects((prev) => [...prev, fromApi(created)]);
    setProjectId(created.id);
  }, []);

  const createFromTemplate = useCallback(async (templateId: string) => {
    const created = await postFromTemplate(templateId);
    setProjects((prev) => [...prev, fromApi(created)]);
    setProjectId(created.id);
  }, []);

  const renameProject = useCallback(async (id: string, name: string) => {
    const p = projectsRef.current.find((x) => x.id === id);
    if (!p) return;
    const saved = await putProject(id, { ...toBody(p), name });
    setProjects((prev) => prev.map((x) => (x.id === id ? { ...x, name: saved.name } : x)));
  }, []);

  const deleteProject = useCallback(async (id: string) => {
    unsaved.current.delete(id);
    await removeProject(id);
    const list = (await getProjects()).map(fromApi);
    // Les réglages en cours de saisie des autres projets priment sur la version enregistrée.
    setProjects((prev) => list.map((p) => prev.find((x) => x.id === p.id && x.id !== id) ?? p));
    if (activeIdRef.current === id) {
      // Même identifiant recréé (premier projet) : l'effet ne se relance pas, on vide donc ici.
      setSnapshot(EMPTY_SNAPSHOT);
      setProjectId(list[0].id);
    }
    setLastCollects((prev) => ({ ...prev, [id]: null }));
    setDataVersion((v) => v + 1);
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
    if (!projectId) return;
    if (!alertLevels.length) {
      setAlerts([]);
      return;
    }
    let cancelled = false;
    getAlerts(projectId, dataSource, alertThreshold, alertLevels)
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
  }, [projectId, dataSource, alertThreshold, alertLevels, dataVersion]);

  const unreadAlerts = alerts.filter((a) => !seenIds.includes(`${projectId}:${a.id}`)).length;
  const markAlertsRead = useCallback(() => {
    setSeenIds((prev) => {
      const next = Array.from(new Set([...prev, ...alerts.map((a) => `${projectId}:${a.id}`)]));
      localStorage.setItem(SEEN_KEY, JSON.stringify(next));
      return next;
    });
  }, [alerts, projectId]);

  useEffect(() => {
    document.body.classList.toggle("dark", darkMode);
  }, [darkMode]);

  const runCollect = useCallback(async (p: Project, start: () => Promise<CollectResponse>) => {
    setIsCollecting(true);
    setErrorMsg("");
    try {
      const data = await start();
      // L'utilisateur a pu changer de projet pendant la collecte.
      if (activeIdRef.current === p.id) setSnapshot(data.snapshot);
      setProjects((prev) =>
        prev.map((x) =>
          x.id === p.id ? { ...x, runs: [data.run, ...x.runs], documentCount: data.snapshot.clean_count } : x,
        ),
      );
      setLastCollects((prev) => ({
        ...prev,
        [p.id]: {
          keywords: data.keywords,
          keyword_matches: data.keyword_matches,
          ignored_settings: data.ignored_settings,
          sources: data.sources,
        },
      }));
      setDataVersion((v) => v + 1);
    } catch (e) {
      setErrorMsg(
        e instanceof ApiError
          ? `La collecte a été refusée : ${e.message}`
          : "Erreur lors de la collecte. Vérifiez que l'API est lancée.",
      );
    } finally {
      setIsCollecting(false);
    }
  }, []);

  const collect = useCallback(async () => {
    const p = projectsRef.current.find((x) => x.id === activeIdRef.current);
    if (!p) return;
    const { name: _name, ...settings } = toBody(p);
    if (!settings.keywords.length || !settings.source_types.length) {
      setErrorMsg("Indiquez au moins un mot-clé et un type de source dans Configurer.");
      return;
    }
    await runCollect(p, () => postCollect({ ...settings, project_id: p.id }));
  }, [runCollect]);

  const replay = useCallback(async (runId: string) => {
    const p = projectsRef.current.find((x) => x.id === activeIdRef.current);
    if (p) await runCollect(p, () => postReplay(p.id, runId));
  }, [runCollect]);

  const value = useMemo<VeilleState>(
    () => ({
      projects, projectId, project: active?.name ?? "", selectProject: setProjectId,
      createProject, createFromTemplate, renameProject, deleteProject, dataVersion, lockOf, markAnalysed,
      searchQuery, setSearchQuery,
      darkMode, toggleDarkMode: () => setDarkMode((d) => !d),
      goal: active?.goal ?? "", setGoal: (goal) => update({ goal }),
      theme: active?.theme ?? DEFAULT_THEME, setTheme: (theme) => update({ theme }),
      keywordsText: active?.keywordsText ?? "", setKeywordsText: (keywordsText) => update({ keywordsText }),
      competitorsText: active?.competitorsText ?? "",
      setCompetitorsText: (competitorsText) => update({ competitorsText }),
      sourceTypes: active?.sourceTypes ?? [],
      toggleSourceType: (t) => update((p) => ({ sourceTypes: toggle(p.sourceTypes, t) })),
      customUrlType: active?.customUrlType ?? "html", setCustomUrlType: (customUrlType) => update({ customUrlType }),
      urlsInput: active?.urlsInput ?? "", setUrlsInput: (urlsInput) => update({ urlsInput }),
      socialPlatforms: active?.socialPlatforms ?? [],
      toggleSocial: (p) => update((x) => ({ socialPlatforms: toggle(x.socialPlatforms, p) })),
      snapshot, runHistory, isCollecting, errorMsg, collect, replay, lastCollect, sourcesInfo,
      domains: active?.domains ?? [], setDomains: (domains) => update({ domains }),
      geography: active?.geography ?? {}, setGeography: (geography) => update({ geography }),
      periodDays: active?.periodDays ?? 90, setPeriodDays: (periodDays) => update({ periodDays }),
      country: active?.country ?? "MA", setCountry: (country) => update({ country }),
      dataSource, setDataSource, alertThreshold, setAlertThreshold,
      alertLevels, toggleAlertLevel: (l) => setAlertLevels((prev) => toggle(prev, l) as AlertLevel[]),
      alerts, alertsWeek, alertsError, unreadAlerts, markAlertsRead,
    }),
    [projects, projectId, active, createProject, createFromTemplate, renameProject, deleteProject, dataVersion, lockOf, markAnalysed, update,
     searchQuery, darkMode, snapshot, runHistory, isCollecting, errorMsg, collect, replay, lastCollect, sourcesInfo,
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
