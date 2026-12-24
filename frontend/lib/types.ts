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
  /** Le journal des recherches existe (absent des collectes les plus anciennes). */
  logged?: boolean;
  replay_of?: string;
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

export const LANGUAGES = ["fr", "en", "ar"] as const;
export type Language = (typeof LANGUAGES)[number];
export type Terms = Partial<Record<Language, string[]>>;

/** Partie du rapport où sortent les articles d'un domaine ; vide : déduite du nom. */
export type DomainSection = "" | "marche" | "concurrents" | "technologie" | "clients" | "reglementation";

/** Domaine de veille : un des mots, croisé avec un mot du contexte et le pays. */
export type SearchDomain = { name: string; terms: Terms; context: Terms; use_geography: boolean; use_arxiv: boolean; section: DomainSection };

export type ProjectSettings = {
  goal: string;
  theme: string;
  keywords: string[];
  competitors: string[];
  source_types: string[];
  custom_url_type: "html" | "rss";
  urls: string[];
  social_platforms: string[];
  domains: SearchDomain[];
  geography: Terms;
  period_days: number;
  /** Édition de Google News, en deux lettres. */
  country: string;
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

// ── Modèles, journal des recherches et faits sourcés ──

export type ProjectTemplate = { id: string; name: string; description: string; domains: string[] };

export type ChangedDoc = { title: string; url: string; published: string };

export type RunLogData = RunItem & {
  queries: {
    name: string; type: string; url: string; domain: string; language: string; query: string;
    read: number; documents: number; saved: number; error: string;
  }[];
  /** Différences avec la collecte précédente des mêmes recherches ; null si rien n'est comparable. */
  changes: {
    previous_id: string; previous_started_at: string;
    /** Recherches qui ont répondu les deux fois, sur le total. */
    compared_queries: number; total_queries: number;
    new_count: number; gone_count: number; same_count: number;
    new: ChangedDoc[]; gone: ChangedDoc[];
  } | null;
};

export type FactBody = {
  category: string; subject: string; metric: string;
  /** Un nombre si une unité est donnée, sinon un texte. */
  value: string;
  unit: string; segment: string; period: string;
  source_name: string; source_url: string; source_date: string | null; collected_on: string;
  confidence: string; verified: boolean; note: string;
  /** Repris dans le résumé et le tableau de bord du rapport. */
  key_indicator: boolean; definition: string;
};

export type Fact = FactBody & { id: string };

/** Catégories et niveaux de confiance : identifiant → libellé. */
export type FactsData = { facts: Fact[]; categories: Record<string, string>; confidences: Record<string, string> };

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

// ── Opportunités (GET/PUT /api/analysis) ──

export type Criterion = { id: string; name: string; weight: number; help: string };
export type Segment = { name: string; scores: Record<string, number>; reason: string; facts: string[] };
export type Scenario = { name: string; growth: number; assumptions: string };
export type Recommendation = { priority: number; action: string; horizon: string; indicator: string; facts: string[] };
export type Risk = { name: string; type: string; likelihood: number; impact: number; mitigation: string; facts: string[] };

/** `facts` : faits qui justifient un choix, sous la forme « sujet|mesure ». */
export type Analysis = {
  criteria: Criterion[];
  segments: Segment[];
  scenario_base: { fact: string; months: number; target: string; label: string } | null;
  scenarios: Scenario[];
  recommendations: Recommendation[];
  decisions: string[];
  risks: Risk[];
  reviewed: boolean;
};

export type AnalysisData = {
  analysis: Analysis;
  ranking: { name: string; total: number }[];
  scenarios: {
    fact: Fact;
    yearly: number;
    target: string;
    label: string;
    months: number;
    scenarios: (Scenario & { volume: number })[];
  } | null;
};

// ── Réglages du rapport (GET/PUT /api/report-settings) ──

export type ReportFeature = { label: string; metric: string; unit: string; price_ratio: boolean; not_comparable: string };

export type ReportSettings = {
  features: ReportFeature[];
  sales_metric: string;
  customer_topics: { name: string; words: string[] }[];
  missing_data: string[];
  limits: string[];
};

// ── Rapport en 10 parties (GET /api/report) ──

export type ReportCell = string | { text: string; url: string };
export type ReportBlock =
  | { type: "text" | "missing" | "subtitle"; text: string }
  | { type: "list"; items: string[] }
  | { type: "table"; headers: string[]; rows: ReportCell[][]; widths: number[] }
  | { type: "bars"; title: string; unit: string; items: [string, number][] }
  | { type: "lines"; title: string; labels: string[]; series: Record<string, number[]> };

export type Report = {
  title: string;
  goal: string;
  generated_at: string;
  sections: { number: number; title: string; blocks: ReportBlock[] }[];
};

// ── Agents IA (GET /api/agents) ──

export type AgentJob = {
  agent: "recherche" | "rapport";
  state: "en cours" | "terminé" | "arrêté" | "échec";
  steps: string[];
  error: string;
  seconds: number;
};

export type SearchPlan = {
  /** Vide : règles fixes, sans modèle. */
  model: string;
  generated_at: string;
  domains: SearchDomain[];
  geography: Terms;
  notes: string[];
  results: {
    domain: string;
    language: Language;
    /** Rang de l'essai gardé dans `tries`. */
    kept: number;
    verdict: string;
    tries: { query: string; read: number; relevant: number; examples: string[]; change: string; error: string }[];
  }[];
};

export type AgentReport = {
  model: string;
  generated_at: string;
  reviewed: boolean;
  statements: { id: string; part: number; text: string; refs: string[]; sources: { text: string; url: string }[] }[];
  rejected: { part: number; text: string; reason: string }[];
};

export type AgentsData = {
  /** Modèles installés ; null si Ollama ne répond pas. */
  models: string[] | null;
  job: AgentJob | null;
  search: SearchPlan | null;
  report: AgentReport | null;
  evidence_count: number;
};
