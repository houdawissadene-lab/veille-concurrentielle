"""Journal des collectes : recherches exactes, et ce qui change d'une collecte à l'autre."""
from typing import Any

from src.sources.strategy import SearchSource

QUERY_FIELDS = ("name", "type", "url", "domain", "language", "query", "read", "documents", "saved", "error")
MAX_LISTED = 50


def short_id(record_id: str) -> str:
    """Fin de l'identifiant stable du document : assez pour le reconnaître, sans alourdir l'historique."""
    return record_id.rpartition("_")[2][:16]


def log_entry(sources: list[dict[str, Any]]) -> dict[str, Any]:
    """Partie du journal enregistrée avec la collecte."""
    return {"queries": [{**{f: s.get(f, "") for f in QUERY_FIELDS},
                         "document_ids": [short_id(i) for i in s.get("record_ids", [])]} for s in sources]}


def replay_sources(run: dict[str, Any]) -> list[SearchSource]:
    """Les mêmes adresses que la première fois, y compris les recherches de secours."""
    return [SearchSource(name=q["name"], url=q["url"], type=q["type"], domain=q["domain"],
                         language=q["language"], query=q["query"]) for q in run["queries"]]


def _found(run: dict[str, Any], urls: set[str] | None = None) -> set[str]:
    return {i for q in run["queries"] if urls is None or q["url"] in urls for i in q["document_ids"]}


def compare(run: dict[str, Any], runs: list[dict[str, Any]], bundles: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Articles apparus et articles qui ne sortent plus, par rapport à la collecte précédente des mêmes recherches.

    Seules comptent les recherches qui ont répondu les deux fois : une panne d'un seul côté
    ferait croire que ses articles sont apparus ou ont disparu.
    """
    def urls(r, answered=False):
        return {q["url"] for q in r.get("queries", []) if not (answered and q["error"])}

    older = runs[runs.index(run) + 1:]
    before = next((r for r in older if urls(r) == urls(run) and urls(r, True) & urls(run, True)), None)
    if before is None:
        return None
    common = urls(run, True) & urls(before, True)
    now, old = _found(run, common), _found(before, common)
    new, gone = now - _found(before), old - _found(run)
    documents = {short_id(b["record_id"]): b["document_record"] for b in bundles}

    def listed(ids):
        found = [documents[i] for i in ids if i in documents]
        found.sort(key=lambda d: d["published_at"] or "", reverse=True)
        return [{"title": d["title"], "url": d["source_url"] or "", "published": d["published_at"] or ""}
                for d in found[:MAX_LISTED]]

    return {"previous_id": before["id"], "previous_started_at": before["started_at"],
            "compared_queries": len(common), "total_queries": len(urls(run)),
            "new_count": len(new), "gone_count": len(gone), "same_count": len(now & old),
            "new": listed(new), "gone": listed(gone)}
