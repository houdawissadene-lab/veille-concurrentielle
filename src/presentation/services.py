"""Accès aux données pour l'API de présentation.

La couche Présentation ne calcule aucune analyse : elle lit le stockage
(Membre 1) et passe les données à la couche Intelligence (Membre 4).
"""
import logging
from datetime import date
from typing import Any

from src.common.models import CleanDocument
from src.intelligence.analyzer import keyword_trends
from src.intelligence.demo_data import make_demo_bundles
from src.intelligence.report import analyze_processed_bundles
from src.storage.database import Storage

logger = logging.getLogger(__name__)


def load_documents(storage: Storage | None = None) -> tuple[list, list[CleanDocument]]:
    """Renvoie (documents bruts, documents nettoyés) depuis le stockage."""
    own_storage = storage is None
    storage = storage or Storage()
    try:
        return storage.load_raw(), storage.load_clean()
    finally:
        if own_storage:
            storage.close()


def documents_to_bundles(docs: list[CleanDocument]) -> list[dict[str, Any]]:
    """Adapte les documents nettoyés au format attendu par l'Intelligence.

    Provisoire : `load_clean()` ne renvoie ni le prix ni le concurrent.
    À remplacer quand le stockage fournira les bundles traités.
    """
    return [
        {
            "record_id": d.url or d.title,
            "source_name": d.source,
            "source_url": d.url,
            "published_at": d.published or None,
            "competitor": None,
            "price": None,
            "currency": None,
            "document_record": {
                "title": d.title,
                "clean_text": d.content,
                "keywords_found": list(d.keywords),
            },
        }
        for d in docs
    ]


def snapshot(storage: Storage | None = None) -> dict[str, Any]:
    """Compteurs de collecte et documents nettoyés, pour l'écran Collecter."""
    raw_docs, clean_docs = load_documents(storage)
    raw_count, clean_count = len(raw_docs), len(clean_docs)
    return {
        "raw_count": raw_count,
        "clean_count": clean_count,
        "rejected_count": max(0, raw_count - clean_count),
        "validity_rate": round(clean_count / raw_count * 100, 1) if raw_count else 100.0,
        "trends": keyword_trends(clean_docs),
        "documents": [
            {"title": d.title, "source": d.source, "url": d.url, "published": d.published,
             "keywords": d.keywords, "content": d.content}
            for d in clean_docs
        ],
    }


def iso_week(day: date) -> str:
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def reference_week(weeks: list[str], today: date | None = None) -> str | None:
    """Dernière semaine TERMINÉE ayant des données.

    La semaine en cours est incomplète : la comparer à une semaine entière
    donnerait de fausses baisses. On choisit donc quelle semaine afficher,
    sans modifier le calcul de la couche Intelligence.
    """
    current = iso_week(today or date.today())
    complete = [w for w in weeks if w < current]
    return max(complete) if complete else None


def dashboard(source: str = "stockage", storage: Storage | None = None,
              today: date | None = None) -> dict[str, Any]:
    """Résultats de l'Intelligence pour le tableau de bord.

    source = "demo" : données fictives du Membre 4 (aucune base nécessaire).
    source = "stockage" : documents réellement collectés.
    """
    if source == "demo":
        bundles = make_demo_bundles()
    else:
        _, clean_docs = load_documents(storage)
        bundles = documents_to_bundles(clean_docs)
        if not bundles:
            logger.warning("Aucun document collecté : tableau de bord vide")
    report = analyze_processed_bundles(bundles)
    logger.info("Tableau de bord calculé (%s, %d documents)", source, len(bundles))
    return {
        "source": source,
        "document_count": len(bundles),
        "availability": availability(bundles),
        "latest_publication": latest_publication(bundles),
        "current_week": iso_week(today or date.today()),
        "reference_week": reference_week(list(report["weekly_keyword_changes"]), today),
        **report,
    }


def availability(bundles: list[dict[str, Any]]) -> dict[str, bool]:
    """Indique quelles données sont présentes, pour masquer les blocs vides.

    Simple contrôle de présence, pas une analyse. Provisoire : la liste des
    analyses disponibles doit venir de la couche Intelligence (Membre 4).
    """
    return {
        "documents": bool(bundles),
        "dates": any(b.get("published_at") for b in bundles),
        "competitors": any(b.get("competitor") for b in bundles),
        "prices": any(b.get("price") is not None for b in bundles),
    }


def latest_publication(bundles: list[dict[str, Any]]) -> str | None:
    """Date de publication la plus récente, pour l'indicateur de fraîcheur."""
    dates = [str(b["published_at"]) for b in bundles if b.get("published_at")]
    return max(dates) if dates else None


def keyword_matches(docs: list[dict[str, Any]], keywords: list[str]) -> int:
    """Nombre de documents où au moins un des mots-clés a été repéré."""
    wanted = {k.lower() for k in keywords}
    return sum(1 for d in docs if wanted & {k.lower() for k in d.get("keywords", [])})
