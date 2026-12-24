"""Accès aux données pour l'API de présentation.

La couche Présentation ne calcule aucune analyse : elle lit le stockage
(Membre 1) et passe les données à la couche Intelligence (Membre 4).
"""
import logging
import re
from contextlib import contextmanager
from datetime import date
from typing import Any
from urllib.parse import urlparse

from src.common.models import CleanDocument
from src.intelligence.analyzer import keyword_trends
from src.intelligence.demo_data import make_demo_bundles
from src.intelligence.insights import detailed_insights, detailed_swot
from src.intelligence.report import analyze_processed_bundles
from src.presentation.projects import DEFAULT_ID, ProjectNotFound, get_project, list_projects, public
from src.processing.cleaner import find_keywords
from src.processing.competitors import detect_competitors
from src.storage.database import Storage

logger = logging.getLogger(__name__)


@contextmanager
def open_storage(storage: Storage | None = None):
    """Stockage fourni par l'appelant, sinon ouvert puis fermé ici."""
    own_storage = storage is None
    storage = storage or Storage()
    try:
        yield storage
    finally:
        if own_storage:
            storage.close()


def load_documents(storage: Storage | None = None,
                   project_id: str = DEFAULT_ID) -> tuple[list, list[CleanDocument]]:
    """Renvoie (documents bruts, documents nettoyés) d'un projet, réglages actuels non appliqués."""
    with open_storage(storage) as s:
        return s.load_raw(project_id), s.load_clean(project_id)


def load_bundles(storage: Storage | None = None, project_id: str = DEFAULT_ID) -> list[dict[str, Any]]:
    """Documents d'un projet qui concernent ses réglages actuels, au format de l'Intelligence."""
    with open_storage(storage) as s:
        try:
            project = get_project(s, project_id)
        except ProjectNotFound:
            return []
        return apply_settings(s.load_bundles(project_id), project)


def apply_settings(bundles: list[dict[str, Any]], project: dict[str, Any]) -> list[dict[str, Any]]:
    """Garde les documents qui citent un mot-clé ou un concurrent actuel, ou trouvés pour un domaine actuel.

    Les mots-clés et les concurrents enregistrés datent de la collecte ; s'ils ont changé
    depuis, on les recherche de nouveau dans le texte. Rien n'est modifié dans le stockage.
    Les pages dont l'utilisateur a donné l'URL sont toujours gardées.
    """
    keywords, competitors = project["keywords"], project["competitors"]
    if not keywords and not competitors:
        return bundles
    domains = {d["name"] for d in project.get("domains", [])}
    own_pages = {urlparse(u).netloc for u in project["urls"]}
    kept = []
    for bundle in bundles:
        doc = bundle["document_record"]
        cited_keywords = find_keywords(doc["clean_text"], keywords)
        # clean_text commence par le titre : on l'enlève pour ne pas le compter deux fois.
        cited = detect_competitors(doc["title"], doc["clean_text"].removeprefix(doc["title"]), competitors)
        if cited_keywords or cited or domains & set(doc.get("domains", [])) or doc["source_name"] in own_pages:
            main = cited[0] if cited else None
            kept.append({**bundle, "competitor": main, "document_record": {
                **doc, "keywords_found": cited_keywords, "competitor": main, "competitors": cited}})
    return _without_repeats(kept)


def _without_repeats(bundles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Retire les articles de GDELT déjà trouvés par Google News, dont l'adresse est différente."""
    def headline(bundle):
        title = bundle["document_record"]["title"].rpartition(" - ")[0]
        return re.sub(r"\W+", " ", title.lower()).strip()

    def is_from(bundle, name):
        return bundle["document_record"]["source_name"].startswith(name)

    known = {headline(b) for b in bundles if is_from(b, "Google News")}
    return [b for b in bundles if not (is_from(b, "GDELT") and headline(b) in known)]


def projects_with_counts() -> list[dict[str, Any]]:
    """Projets et nombre de documents de chacun, pour l'écran Projets."""
    with open_storage() as s:
        return [{**public(p), "document_count": len(apply_settings(s.load_bundles(p["id"]), p))} for p in list_projects(s)]


def snapshot(storage: Storage | None = None, project_id: str = DEFAULT_ID) -> dict[str, Any]:
    """Compteurs de collecte et documents à afficher, pour l'écran Collecter.

    raw_count = clean_count (affichés) + hidden_count (hors des réglages actuels ou déjà vus) + rejected_count (doublons).
    """
    with open_storage(storage) as s:
        raw_docs, stored_docs = load_documents(s, project_id)
        records = [b["document_record"] for b in load_bundles(s, project_id)]
    clean_docs = [CleanDocument(d["source_name"], d["source_url"] or "", d["title"], d["clean_text"],
                                d["published_at"] or "", d["keywords_found"]) for d in records]
    raw_count, stored_count = len(raw_docs), len(stored_docs)
    return {
        "raw_count": raw_count,
        "clean_count": len(clean_docs),
        "hidden_count": max(0, stored_count - len(clean_docs)),
        "rejected_count": max(0, raw_count - stored_count),
        "validity_rate": round(stored_count / raw_count * 100, 1) if raw_count else 100.0,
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
              today: date | None = None, project_id: str = DEFAULT_ID) -> dict[str, Any]:
    """Résultats de l'Intelligence pour le tableau de bord.

    source = "demo" : données fictives du Membre 4 (aucune base nécessaire).
    source = "stockage" : documents réellement collectés pour ce projet.
    """
    if source == "demo":
        bundles = make_demo_bundles()
    else:
        bundles = load_bundles(storage, project_id)
        if not bundles:
            logger.warning("Aucun document collecté : tableau de bord vide")
    report = analyze_processed_bundles(bundles)
    week = reference_week(list(report["weekly_keyword_changes"]), today)
    logger.info("Tableau de bord calculé (%s, %d documents)", source, len(bundles))
    return {
        "source": source,
        "document_count": len(bundles),
        "availability": availability(bundles),
        "latest_publication": latest_publication(bundles),
        "current_week": iso_week(today or date.today()),
        "reference_week": week,
        **report,
        "swot_by_competitor": {name: detailed_swot(name, bundles) for name in report["swot_by_competitor"]},
        "insights": detailed_insights(bundles, report["weekly_keyword_changes"], week),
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
