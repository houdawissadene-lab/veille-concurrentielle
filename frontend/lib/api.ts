// Appels vers l'API Python. Le frontend ne parle jamais directement au pipeline.
import type { CollectRequest, CollectResponse, Snapshot } from "./types";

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

export const csvExportUrl = `${API_BASE}/api/export/csv`;

/** Découpe un texte en liste, sans éléments vides. */
export function splitList(text: string, separator: string | RegExp): string[] {
  return text
    .split(separator)
    .map((item) => item.trim())
    .filter(Boolean);
}
