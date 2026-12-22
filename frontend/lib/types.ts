// Formats renvoyés par l'API Python (src/presentation/api.py).

export type DocItem = {
  title: string;
  source: string;
  url: string;
  published: string;
  keywords: string[];
  content: string;
};

export type RunItem = {
  id: string;
  started_at: string;
  duration: string;
  status: string;
  /** Réglages de la collecte (absents des collectes les plus anciennes). */
  keywords?: string[];
  competitors?: string[];
  saved: number;
  rejected: number;
};

export type Snapshot = {
  raw_count: number;
  clean_count: number;
  /** Documents gardés mais sans lien avec les réglages actuels du projet. */
  hidden_count: number;
  rejected_count: number;
  validity_rate: number;
  trends: Record<string, number>;
  documents: DocItem[];
};

// ── Projets (GET /api/projects) : réglages, historique et documents séparés ──

export type ProjectSettings = {
  goal: string;
  theme: string;
  keywords: string[];
  competitors: string[];
  source_types: string[];
  custom_url_type: "html" | "rss";
  urls: string[];
  social_platforms: string[];
};

export type ProjectBody = ProjectSettings & { name: string };

export type ProjectApi = ProjectBody & {
  id: string;
  created_at: string;
  runs: RunItem[];
  document_count?: number;
};

export type CollectRequest = ProjectSettings & { project_id: string };

export type CollectResponse = {
  run: RunItem;
  trends: Record<string, number>;
  snapshot: Snapshot;
  keywords: string[];
  keyword_matches: number;
  ignored_settings: string[];
  /** Sources interrogées : documents lus, puis gardés (les flux de médias sont filtrés sur le sujet). */
  sources: { name: string; url: string; type: string; read: number; documents: number; error: string }[];
};

export type SourcesInfo = {
  sources: { name: string; url: string; type: string }[];
  supported: {
    source_types: string[];
    social_platforms: string[];
    /** Plateforme → raison de l'indisponibilité. */
    unavailable_platforms: Record<string, string>;
  };
};

export const EMPTY_SNAPSHOT: Snapshot = {
  raw_count: 0,
  clean_count: 0,
  hidden_count: 0,
  rejected_count: 0,
  validity_rate: 100,
  trends: {},
  documents: [],
};

// ── Tableau de bord (GET /api/dashboard) : résultats de la couche Intelligence ──

export type DashboardSource = "stockage" | "demo";

export type KeywordChange = {
  count: number;
  previous_count: number | null;
  change: number | null;
  pct_change: number | null;
  status: "initial" | "stable" | "hausse" | "baisse" | "nouveau";
};

export type PriceStats = { count: number; min: number; max: number; average: number };

export type SourceRef = { record_id: string; title: string; url: string };

export type CompetitorProfile = {
  competitor: string;
  document_count: number;
  topics: Record<string, number>;
  keywords: Record<string, number>;
  price_stats_by_currency: Record<string, PriceStats>;
  latest_publication: string | null;
  sources: SourceRef[];
};

export type SwotFinding = { statement: string; source_ids: string[] };

export type SwotResult = {
  competitor: string;
  swot: Record<"strengths" | "weaknesses" | "opportunities" | "threats", SwotFinding[]>;
  sources: Record<string, { title: string; url: string }>;
  requires_human_review: boolean;
  method: string;
};

export type ToneCounts = { positif: number; negatif: number; indetermine: number };

/** Analyse détaillée par règles sur les mots des titres (src/intelligence/insights.py). */
export type Insights = {
  summary: string[];
  competitors: {
    competitor: string;
    documents: number;
    share_pct: number;
    last_week: KeywordChange | null;
    tone: ToneCounts;
    themes: Record<string, number>;
    publishers: Record<string, number>;
  }[];
  weekly_competitor_counts: Record<string, Record<string, number>>;
  themes: { theme: string; count: number; by_competitor: Record<string, number> }[];
  without_theme: number;
  tone: ToneCounts;
  publishers: Record<string, number>;
  highlights: {
    title: string;
    url: string;
    publisher: string;
    published: string | null;
    media_count: number;
    reasons: string[];
  }[];
};

export type Dashboard = {
  source: DashboardSource;
  document_count: number;
  availability: { documents: boolean; dates: boolean; competitors: boolean; prices: boolean };
  latest_publication: string | null;
  current_week: string;
  reference_week: string | null;
  weekly_keyword_counts: Record<string, Record<string, number>>;
  weekly_keyword_changes: Record<string, Record<string, KeywordChange>>;
  competitors: {
    competitor_count: number;
    total_documents_with_competitor: number;
    competitors: CompetitorProfile[];
  };
  swot_by_competitor: Record<string, SwotResult>;
  insights: Insights;
};

// ── Alertes (GET /api/alerts) ──

export type AlertLevel = "baisse" | "variation" | "opportunite";

export type AlertItem = {
  id: string;
  level: AlertLevel;
  label: string;
  week: string;
  keyword: string;
  message: string;
  count: number;
  previous_count: number | null;
  pct_change: number | null;
};

export type AlertsResponse = {
  source: DashboardSource;
  threshold_pct: number;
  week: string | null;
  current_week: string;
  levels: AlertLevel[];
  alerts: AlertItem[];
};
