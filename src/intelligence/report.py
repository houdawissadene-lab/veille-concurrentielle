"""Point d'entrée des analyses pour la couche Présentation (sans modifier le pipeline)."""
from __future__ import annotations

from typing import Any, Iterable

from src.common.models import CleanDocument, ProcessedBundle
from src.intelligence.analyzer import keyword_trends_by_week, weekly_trend_changes
from src.intelligence.competitors import compare_competitors, rule_based_swot


def analyze_processed_bundles(
    bundles: Iterable[ProcessedBundle | dict[str, Any]],
    *, stable_threshold_pct: float = 20.0,
) -> dict[str, Any]:
    """Analyse le résultat de `run_pipeline()` et renvoie un dictionnaire JSON-compatible.

    Aucun accès direct au stockage : appel possible depuis la Présentation ou un futur pipeline.
    """
    rows = [b.model_dump(mode="json") if isinstance(b, ProcessedBundle) else b for b in bundles]
    clean_docs = []
    for row in rows:
        doc = row.get("document_record") or {}
        clean_docs.append(CleanDocument(
            source=str(row.get("source_name") or doc.get("source_name") or ""),
            url=str(row.get("source_url") or doc.get("source_url") or ""),
            title=str(doc.get("title") or ""),
            content=str(doc.get("clean_text") or ""),
            published=str(row.get("published_at") or doc.get("published_at") or ""),
            keywords=list(doc.get("keywords_found") or []),
        ))
    weekly = keyword_trends_by_week(clean_docs)
    competition = compare_competitors(rows)
    return {
        "weekly_keyword_counts": weekly,
        "weekly_keyword_changes": weekly_trend_changes(weekly, stable_threshold_pct),
        "competitors": competition,
        "swot_by_competitor": {
            p["competitor"]: rule_based_swot(p["competitor"], rows)
            for p in competition["competitors"]
        },
    }
