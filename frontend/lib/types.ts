// Formats renvoyés par l'API Python (src/presentation/api.py).

export type DocItem = {
  title: string;
  source: string;
  url: string;
  keywords: string[];
  content: string;
};

export type RunItem = {
  id: string;
  started_at: string;
  duration: string;
  status: string;
  saved: number;
  rejected: number;
};

export type Snapshot = {
  raw_count: number;
  clean_count: number;
  rejected_count: number;
  validity_rate: number;
  trends: Record<string, number>;
  documents: DocItem[];
};

export type CollectRequest = {
  goal: string;
  theme: string;
  keywords: string[];
  source_types: string[];
  custom_url_type: "html" | "rss";
  urls: string[] | null;
  social_platforms: string[] | null;
};

export type CollectResponse = {
  run: RunItem;
  trends: Record<string, number>;
  snapshot: Snapshot;
};

export const EMPTY_SNAPSHOT: Snapshot = {
  raw_count: 0,
  clean_count: 0,
  rejected_count: 0,
  validity_rate: 100,
  trends: {},
  documents: [],
};
