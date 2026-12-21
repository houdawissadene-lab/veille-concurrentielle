// Appels vers l'API Python. Le frontend ne parle jamais directement au pipeline.
import type {
  AlertLevel,
  AlertsResponse,
  CollectRequest,
  CollectResponse,
  Dashboard,
  DashboardSource,
  Snapshot,
  SourcesInfo,
} from "./types";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json() as Promise<T>;
}

export function getResults(): Promise<Snapshot> {
  return request<Snapshot>("/api/results");
}

export function postCollect(body: CollectRequest): Promise<CollectResponse> {
  return request<CollectResponse>("/api/collect", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function getDashboard(source: DashboardSource): Promise<Dashboard> {
  return request<Dashboard>(`/api/dashboard?source=${source}`);
}

export function getSources(): Promise<SourcesInfo> {
  return request<SourcesInfo>("/api/sources");
}

export function getAlerts(source: DashboardSource, threshold: number, levels: AlertLevel[]): Promise<AlertsResponse> {
  const params = new URLSearchParams({ source, threshold: String(threshold) });
  levels.forEach((l) => params.append("level", l));
  return request<AlertsResponse>(`/api/alerts?${params}`);
}

function withParams(path: string, params: Record<string, string | undefined>): string {
  const q = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => v && q.set(k, v));
  const qs = q.toString();
  return `${API_BASE}${path}${qs ? `?${qs}` : ""}`;
}

export function csvExportUrl(filters: { source?: string; keyword?: string; since?: string } = {}): string {
  return withParams("/api/export/csv", filters);
}

export function pdfExportUrl(project: string, source: DashboardSource, threshold: number): string {
  return withParams("/api/export/pdf", { project, source, threshold: String(threshold) });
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
