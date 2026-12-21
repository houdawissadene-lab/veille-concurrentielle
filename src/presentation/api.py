"""API REST de la couche Présentation, utilisée par le frontend Next.js (dossier frontend/).

Lancement : uvicorn src.presentation.api:app --reload --port 8000
"""
import logging
import os
import time
from datetime import datetime
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from src.pipeline import run
from src.sources.registry import load_sources
from src.sources.selection import (SOCIAL_PLATFORMS, SOURCE_TYPES, UNAVAILABLE_PLATFORMS,
                                   is_web_url, select_sources)
from src.presentation import services
from src.presentation.alerts import LEVELS, AlertRules, alerts_to_dicts, evaluate_alerts
from src.presentation.reports import build_pdf, documents_to_csv, filter_documents, report_filename

logger = logging.getLogger(__name__)

app = FastAPI(title="Radar Marché API", version="1.0.0")

FRONTEND_ORIGINS = os.getenv(
    "FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in FRONTEND_ORIGINS if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

Source = Literal["stockage", "demo"]


class CollectRequest(BaseModel):
    """Configuration saisie dans l'écran Configurer.

    L'objectif et le thème sont seulement affichés : le pipeline ne les utilise pas.
    """
    goal: str = "Surveiller les concurrents et trouver des opportunités"
    theme: str = "Stratégie de prix"
    keywords: list[str] = Field(default_factory=lambda: ["AI", "cloud", "pricing", "features"])
    competitors: list[str] = Field(default_factory=list)
    source_types: list[str] = Field(default_factory=lambda: ["rss", "html"])
    custom_url_type: Literal["html", "rss"] = "html"
    urls: list[str] | None = None
    social_platforms: list[str] | None = None


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/sources")
def get_sources():
    """Sources déclarées dans sources.json et réglages pris en charge."""
    try:
        sources = [{"name": s.name, "url": s.url, "type": s.type} for s in load_sources()]
    except Exception:
        logger.exception("Lecture de la liste des sources impossible")
        sources = []
    return {
        "sources": sources,
        "supported": {
            "source_types": list(SOURCE_TYPES),
            "social_platforms": list(SOCIAL_PLATFORMS),
            "unavailable_platforms": UNAVAILABLE_PLATFORMS,
        },
    }


def _ignored_settings(req: "CollectRequest") -> list[str]:
    """Réglages saisis que la collecte ne peut pas prendre en compte."""
    ignored = []
    if "social_api" in req.source_types:
        platforms = [p for p in req.social_platforms or [] if p not in SOCIAL_PLATFORMS]
        if platforms:
            ignored.append(f"réseaux sociaux {', '.join(platforms)}")
    bad_urls = [u for u in req.urls or [] if not is_web_url(u)]
    if bad_urls:
        ignored.append(f"URLs invalides {', '.join(bad_urls)}")
    return ignored


@app.get("/api/results")
def get_results():
    return services.snapshot()


@app.get("/api/dashboard")
def get_dashboard(source: Source = "stockage"):
    return services.dashboard(source)


@app.post("/api/collect")
def post_collect(req: CollectRequest):
    keywords = [k.strip() for k in req.keywords if k.strip()]
    if not keywords:
        raise HTTPException(status_code=422, detail="Saisissez au moins un mot-clé.")
    competitors = [c.strip() for c in req.competitors if c.strip()]
    t0 = time.perf_counter()
    started = datetime.now()
    source_counts: list[dict] = []
    try:
        sources = select_sources(
            keywords, competitors, source_types=req.source_types, urls=req.urls or [],
            custom_url_type=req.custom_url_type, social_platforms=req.social_platforms or [])
        source_counts = run(keywords, sources=sources, competitors=competitors)
        status = "Succès"
    except Exception:
        logger.exception("Échec de la collecte")
        status = "Échec"
    snap = services.snapshot()
    ignored = _ignored_settings(req)
    if ignored:
        logger.warning("Réglages ignorés : %s", ", ".join(ignored))
    logger.info("Collecte terminée (%s)", status)
    return {
        "run": {
            "id": f"run-{started.strftime('%Y%m%d-%H%M%S')}",
            "started_at": started.strftime("%d/%m/%Y %H:%M"),
            "duration": f"{round(time.perf_counter() - t0, 2)} s",
            "status": status,
            "saved": snap["clean_count"],
            "rejected": snap["rejected_count"],
        },
        "trends": snap["trends"],
        "snapshot": snap,
        "keywords": keywords,
        "keyword_matches": services.keyword_matches(snap["documents"], keywords),
        "ignored_settings": ignored,
        "sources": source_counts,
    }


def _rules(threshold: float, levels: list[str] | None) -> AlertRules:
    try:
        return AlertRules(threshold_pct=threshold, enabled_levels=tuple(levels or LEVELS))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/alerts")
def get_alerts(source: Source = "stockage",
               threshold: float = Query(10.0, ge=0, le=1000, description="Seuil de variation en %"),
               level: list[str] | None = Query(None, description="Niveaux affichés")):
    rules = _rules(threshold, level)
    dashboard = services.dashboard(source)
    alerts = evaluate_alerts(dashboard["weekly_keyword_changes"], rules, week=dashboard["reference_week"]) \
        if dashboard["reference_week"] else []
    return {"source": source, "threshold_pct": rules.threshold_pct,
            "week": dashboard["reference_week"], "current_week": dashboard["current_week"],
            "levels": list(rules.enabled_levels), "alerts": alerts_to_dicts(alerts)}


@app.get("/api/export/csv")
def export_csv(source: str | None = None, keyword: str | None = None, since: str | None = None):
    docs = filter_documents(services.snapshot()["documents"], source=source, keyword=keyword, since=since)
    filename = f"veille_{datetime.now().strftime('%Y%m%d')}.csv"
    logger.info("Export CSV : %d lignes", len(docs))
    return Response(
        content=documents_to_csv(docs).encode("utf-8-sig"),  # BOM : accents lisibles dans Excel
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@app.get("/api/export/pdf")
def export_pdf(project: str = Query("Veille concurrentielle", max_length=80),
               source: Source = "stockage",
               threshold: float = Query(10.0, ge=0, le=1000)):
    dashboard = services.dashboard(source)
    week = dashboard["reference_week"]
    alerts = alerts_to_dicts(evaluate_alerts(dashboard["weekly_keyword_changes"], _rules(threshold, None), week=week)
                             if week else [])
    try:
        pdf = build_pdf(project, dashboard, alerts)
    except Exception as exc:
        raise HTTPException(status_code=500, detail="La génération du rapport a échoué.") from exc
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={report_filename(project)}"},
    )
