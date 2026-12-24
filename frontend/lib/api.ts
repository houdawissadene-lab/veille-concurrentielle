// Appels vers l'API Python. Le frontend ne parle jamais directement au pipeline.
import type {
  AgentJob,
  AgentsData,
  AlertLevel,
  AlertsResponse,
  Analysis,
  AnalysisData,
  CollectRequest,
  CollectResponse,
  ProjectApi,
  ProjectBody,
  Dashboard,
  DashboardSource,
  FactBody,
  FactsData,
  Language,
  ProjectTemplate,
  Report,
  ReportSettings,
  SearchDomain,
  Terms,
  RunLogData,
  Snapshot,
  SourcesInfo,
} from "./types";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

/** Erreur renvoyée par l'API, par opposition à une API injoignable. */
export class ApiError extends Error {}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    const detail = await res.json().then((b) => b.detail, () => null);
    throw new ApiError(typeof detail === "string" ? detail : `HTTP ${res.status}`);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

function send<T>(method: string, path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function getProjects(): Promise<ProjectApi[]> {
  return request<ProjectApi[]>("/api/projects");
}

export function postProject(body: ProjectBody): Promise<ProjectApi> {
  return send<ProjectApi>("POST", "/api/projects", body);
}

export function putProject(id: string, body: ProjectBody): Promise<ProjectApi> {
  return send<ProjectApi>("PUT", `/api/projects/${id}`, body);
}

export function removeProject(id: string): Promise<void> {
  return request<void>(`/api/projects/${id}`, { method: "DELETE" });
}

export function getResults(projectId: string): Promise<Snapshot> {
  return request<Snapshot>(`/api/results?project_id=${projectId}`);
}

export function postCollect(body: CollectRequest): Promise<CollectResponse> {
  return send<CollectResponse>("POST", "/api/collect", body);
}

export function getTemplates(): Promise<ProjectTemplate[]> {
  return request<ProjectTemplate[]>("/api/templates");
}

export function postFromTemplate(id: string): Promise<ProjectApi> {
  return request<ProjectApi>(`/api/templates/${id}`, { method: "POST" });
}

export function getRun(projectId: string, runId: string): Promise<RunLogData> {
  return request<RunLogData>(`/api/runs/${runId}?project_id=${projectId}`);
}

export function postReplay(projectId: string, runId: string): Promise<CollectResponse> {
  return request<CollectResponse>(`/api/runs/${runId}/replay?project_id=${projectId}`, { method: "POST" });
}

export function getFacts(projectId: string): Promise<FactsData> {
  return request<FactsData>(`/api/facts?project_id=${projectId}`);
}

export function postFact(projectId: string, body: FactBody): Promise<void> {
  return send<void>("POST", `/api/facts?project_id=${projectId}`, body);
}

export function putFact(projectId: string, id: string, body: FactBody): Promise<void> {
  return send<void>("PUT", `/api/facts/${id}?project_id=${projectId}`, body);
}

export function removeFact(projectId: string, id: string): Promise<void> {
  return request<void>(`/api/facts/${id}?project_id=${projectId}`, { method: "DELETE" });
}

export function importFacts(projectId: string, csv: string): Promise<{ added: number; updated: number }> {
  return send("POST", `/api/facts/import?project_id=${projectId}`, { csv });
}

export function factsExportUrl(projectId: string): string {
  return withParams("/api/export/facts", { project_id: projectId });
}

export function getAnalysis(projectId: string): Promise<AnalysisData> {
  return request<AnalysisData>(`/api/analysis?project_id=${projectId}`);
}

export function putAnalysis(projectId: string, body: Analysis): Promise<AnalysisData> {
  return send<AnalysisData>("PUT", `/api/analysis?project_id=${projectId}`, body);
}

export function getReport(projectId: string): Promise<Report> {
  return request<Report>(`/api/report?project_id=${projectId}`);
}

export function getReportSettings(projectId: string): Promise<ReportSettings> {
  return request<ReportSettings>(`/api/report-settings?project_id=${projectId}`);
}

export function putReportSettings(projectId: string, body: ReportSettings): Promise<ReportSettings> {
  return send<ReportSettings>("PUT", `/api/report-settings?project_id=${projectId}`, body);
}

export function postSuggestedDomains(market: Terms, competitors: string[]): Promise<SearchDomain[]> {
  return send<SearchDomain[]>("POST", "/api/domains/suggest", { market, competitors });
}

export function getAgents(projectId: string): Promise<AgentsData> {
  return request<AgentsData>(`/api/agents?project_id=${projectId}`);
}

export function startSearchAgent(projectId: string, model: string, languages: Language[]): Promise<AgentJob> {
  return send<AgentJob>("POST", `/api/agents/search?project_id=${projectId}`, { model, languages });
}

export function startReportAgent(projectId: string, model: string): Promise<AgentJob> {
  return send<AgentJob>("POST", `/api/agents/report?project_id=${projectId}`, { model });
}

export function stopAgent(projectId: string): Promise<void> {
  return request<void>(`/api/agents/stop?project_id=${projectId}`, { method: "POST" });
}

export function putReportReview(projectId: string, reviewed: boolean): Promise<void> {
  return send<void>("PUT", `/api/agents/report/review?project_id=${projectId}`, { reviewed });
}

export function removeStatement(projectId: string, id: string): Promise<void> {
  return request<void>(`/api/agents/report/${id}?project_id=${projectId}`, { method: "DELETE" });
}

export function reportExportUrl(projectId: string): string {
  return withParams("/api/export/report", { project_id: projectId });
}

export function getDashboard(projectId: string, source: DashboardSource): Promise<Dashboard> {
  return request<Dashboard>(`/api/dashboard?project_id=${projectId}&source=${source}`);
}

export function getSources(): Promise<SourcesInfo> {
  return request<SourcesInfo>("/api/sources");
}

export function getAlerts(
  projectId: string,
  source: DashboardSource,
  threshold: number,
  levels: AlertLevel[],
): Promise<AlertsResponse> {
  const params = new URLSearchParams({ project_id: projectId, source, threshold: String(threshold) });
  levels.forEach((l) => params.append("level", l));
  return request<AlertsResponse>(`/api/alerts?${params}`);
}

function withParams(path: string, params: Record<string, string | undefined>): string {
  const q = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => v && q.set(k, v));
  const qs = q.toString();
  return `${API_BASE}${path}${qs ? `?${qs}` : ""}`;
}

export function csvExportUrl(
  projectId: string,
  filters: { source?: string; keyword?: string; since?: string } = {},
): string {
  return withParams("/api/export/csv", { project_id: projectId, ...filters });
}

export function pdfExportUrl(projectId: string, project: string, source: DashboardSource, threshold: number): string {
  return withParams("/api/export/pdf", { project_id: projectId, project, source, threshold: String(threshold) });
}

/** Découpe un texte en liste, sans éléments vides. */
export function splitList(text: string, separator: string | RegExp): string[] {
  return text
    .split(separator)
    .map((item) => item.trim())
    .filter(Boolean);
}

/** Date ISO → JJ/MM/AAAA (affichage). */
export function formatDate(iso: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("fr-FR");
}

/** Nombre au format français, avec n décimales au plus. */
export function formatNumber(value: number, decimals = 1): string {
  return value.toLocaleString("fr-FR", { maximumFractionDigits: decimals });
}
