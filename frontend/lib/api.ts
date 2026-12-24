// Appels vers l'API Python. Le frontend ne parle jamais directement au pipeline.
import type {
  AlertLevel,
  AlertsResponse,
  CollectRequest,
  CollectResponse,
  ProjectApi,
  ProjectBody,
  Dashboard,
  DashboardSource,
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
