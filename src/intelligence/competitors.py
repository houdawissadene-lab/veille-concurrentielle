"""Analyse concurrentielle à partir de ProcessedBundle (sans accès direct à la base)."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Iterable

from src.common.models import ProcessedBundle
from src.intelligence.llm_swot import EvidenceDocument, generate_competitor_swot

SWOT_TOPIC_RULES = {
    "strengths": ("innovation", "qualité", "quality", "performance"),
    "weaknesses": ("problème", "retard", "défaut", "panne", "recall"),
    "opportunities": ("croissance", "demande", "expansion", "opportunity"),
    "threats": ("concurrence", "réglementation", "pénurie", "risque", "shortage"),
}


def _records(bundles: Iterable[ProcessedBundle | dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalise une liste de modèles ou de dictionnaires déjà produits par le pipeline."""
    records = []
    for bundle in bundles:
        row = bundle.model_dump(mode="json") if isinstance(bundle, ProcessedBundle) else bundle
        if not isinstance(row, dict):
            raise TypeError("Chaque élément doit être un ProcessedBundle ou un dictionnaire")
        doc = row.get("document_record") or {}
        if not isinstance(doc, dict):
            raise ValueError("document_record doit être un dictionnaire")
        records.append({**row, "document_record": doc})
    return records


def _competitor_names(row: dict[str, Any]) -> list[str]:
    """Tous les concurrents cités par un document, le principal en premier."""
    doc = row["document_record"]
    names = [row.get("competitor") or doc.get("competitor"), *(doc.get("competitors") or [])]
    unique = {n.strip().casefold(): n.strip() for n in reversed(names) if isinstance(n, str) and n.strip()}
    return list(reversed(unique.values()))


def _mentions(row: dict[str, Any], competitor: str) -> bool:
    return competitor.strip().casefold() in {n.casefold() for n in _competitor_names(row)}


def competitor_profiles(bundles: Iterable[ProcessedBundle | dict[str, Any]]) -> list[dict[str, Any]]:
    """I7-I9 : nombre de documents, thèmes, mots-clés, prix et preuves par concurrent.

    Un document qui cite plusieurs concurrents compte pour chacun, mais son prix
    n'est attribué qu'au concurrent principal.
    Les prix ne sont pas additionnés ni comparés entre devises différentes.
    """
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in _records(bundles):
        for name in _competitor_names(row):
            groups[name].append(row)
    profiles = []
    for name, rows in sorted(groups.items()):
        topics: Counter[str] = Counter()
        keywords: Counter[str] = Counter()
        sources = []
        prices: dict[str, list[float]] = defaultdict(list)
        publication_dates = []
        for row in rows:
            doc = row["document_record"]
            topics.update(row.get("topics") or doc.get("topics") or [])
            keywords.update(doc.get("keywords_found") or [])
            url = row.get("source_url") or doc.get("source_url")
            if url:
                sources.append({
                    "record_id": str(row.get("record_id") or doc.get("record_id") or url),
                    "title": str(doc.get("title") or ""),
                    "url": str(url),
                })
            price = row.get("price") if row.get("price") is not None else doc.get("price")
            currency = row.get("currency") or doc.get("currency")
            if isinstance(price, (int, float)) and not isinstance(price, bool) and currency \
                    and _competitor_names(row)[0] == name:
                prices[str(currency)].append(float(price))
            published = row.get("published_at") or doc.get("published_at")
            if published:
                try:
                    publication_dates.append(datetime.fromisoformat(str(published).replace("Z", "+00:00")).isoformat())
                except ValueError:
                    pass
        profiles.append({
            "competitor": name,
            "document_count": len(rows),
            "topics": dict(topics.most_common()),
            "keywords": dict(keywords.most_common()),
            "price_stats_by_currency": {
                c: {"count": len(v), "min": min(v), "max": max(v), "average": sum(v) / len(v)}
                for c, v in sorted(prices.items())
            },
            "latest_publication": max(publication_dates) if publication_dates else None,
            "sources": sources,
        })
    return profiles


def compare_competitors(bundles: Iterable[ProcessedBundle | dict[str, Any]]) -> dict[str, Any]:
    """Comparaison quantitative : on ne conclut pas qui est meilleur par simple volume."""
    rows = _records(bundles)
    profiles = competitor_profiles(rows)
    return {
        "competitor_count": len(profiles),
        "total_documents_with_competitor": sum(1 for r in rows if _competitor_names(r)),
        "competitors": profiles,
    }


def rule_based_swot(
    competitor: str, bundles: Iterable[ProcessedBundle | dict[str, Any]]
) -> dict[str, Any]:
    """Propositions SWOT simples, avec source, basées sur des termes présents.

    Le contexte doit être vérifié par un humain : un mot-clé seul ne prouve pas un fait.
    """
    findings: dict[str, list[dict[str, Any]]] = {k: [] for k in SWOT_TOPIC_RULES}
    sources = {}
    for row in _records(bundles):
        doc = row["document_record"]
        if not _mentions(row, competitor):
            continue
        record_id = str(row.get("record_id") or doc.get("record_id") or "")
        url = row.get("source_url") or doc.get("source_url")
        title = doc.get("title") or ""
        if not record_id or not url:
            continue
        sources[record_id] = {"title": str(title), "url": str(url)}
        text = " ".join([str(title), str(doc.get("clean_text") or ""),
                         " ".join(map(str, row.get("topics") or []))]).casefold()
        for category, terms in SWOT_TOPIC_RULES.items():
            matches = [term for term in terms if term.casefold() in text]
            if matches:
                findings[category].append({
                    "statement": f"Signal à examiner : {', '.join(matches)}",
                    "source_ids": [record_id],
                })
    return {"competitor": competitor, "swot": findings, "sources": sources,
            "requires_human_review": True, "method": "keyword_rules"}


def llm_swot_from_bundles(
    competitor: str, bundles: Iterable[ProcessedBundle | dict[str, Any]], *, llm=None
) -> dict[str, Any]:
    """I12-I16 : adapte les données déjà traitées au module LLM optionnel."""
    documents = []
    for row in _records(bundles):
        doc = row["document_record"]
        if not _mentions(row, competitor):
            continue
        url = row.get("source_url") or doc.get("source_url")
        record_id = row.get("record_id") or doc.get("record_id")
        body = doc.get("clean_text") or ""
        if url and record_id and body:
            documents.append(EvidenceDocument(
                id=str(record_id), url=str(url), title=str(doc.get("title") or ""),
                content=str(body), competitor=competitor,
            ))
    # Le modèle 1B fonctionne mieux avec un contexte réduit. On conserve
    # les trois premiers et trois derniers articles (sans doublons).
    if len(documents) > 6:
        documents = documents[:3] + documents[-3:]
    return generate_competitor_swot(competitor, documents, llm=llm)
