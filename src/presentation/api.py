"""API REST de la couche Présentation, utilisée par le frontend Next.js (dossier frontend/).

Lancement : uvicorn src.presentation.api:app --reload --port 8000
"""
import csv
import io
import logging
import os
import time
from datetime import datetime
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from src.pipeline import run
from src.presentation import services

logger = logging.getLogger(__name__)

app = FastAPI(title="Radar Marché API", version="1.0.0")

FRONTEND_ORIGINS = os.getenv(
    "FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in FRONTEND_ORIGINS if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class CollectRequest(BaseModel):
    """Configuration saisie dans l'écran Configurer.

    Seuls les mots-clés sont transmis au pipeline aujourd'hui : `run()` n'accepte
    pas encore les autres champs (évolution de src/pipeline.py à voter en groupe).
    """
    goal: str = "Surveiller les concurrents et trouver des opportunités"
    theme: str = "Stratégie de prix"
    keywords: list[str] = Field(default_factory=lambda: ["AI", "cloud", "pricing", "features"])
    source_types: list[str] = Field(default_factory=lambda: ["rss", "html"])
    custom_url_type: str = "html"
    urls: list[str] | None = None
    social_platforms: list[str] | None = None


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/results")
def get_results():
    return services.snapshot()


@app.get("/api/dashboard")
def get_dashboard(source: Literal["stockage", "demo"] = "stockage"):
    return services.dashboard(source)


@app.post("/api/collect")
def post_collect(req: CollectRequest):
    keywords = [k.strip() for k in req.keywords if k.strip()]
    if not keywords:
        raise HTTPException(status_code=422, detail="Saisissez au moins un mot-clé.")
    t0 = time.perf_counter()
    started = datetime.now()
    try:
        run(keywords)
        status = "Succès"
    except Exception:
        logger.exception("Échec de la collecte")
        status = "Échec"
    snap = services.snapshot()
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
    }


@app.get("/api/export/csv")
def export_csv():
    snap = services.snapshot()
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["title", "source", "url", "keywords", "content"])
    writer.writeheader()
    for doc in snap["documents"]:
        writer.writerow({**doc, "keywords": ", ".join(doc["keywords"])})
    filename = f"veille_{datetime.now().strftime('%Y%m%d')}.csv"
    logger.info("Export CSV : %d lignes", len(snap["documents"]))
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
