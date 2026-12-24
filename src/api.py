"""API REST FastAPI reliant le frontend Next.js au backend veille-concurrentielle."""
import csv
import io
import time
from datetime import datetime
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from src.intelligence.analyzer import keyword_trends
from src.pipeline import run
from src.storage.database import Storage

app = FastAPI(title="Radar Marché API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CollectRequest(BaseModel):
    goal: str = "Surveiller les concurrents et trouver des opportunités"
    theme: str = "Stratégie de prix"
    keywords: list[str] = ["AI", "cloud", "pricing", "features"]
    source_types: list[str] = ["rss", "html"]
    custom_url_type: str = "html"
    urls: Optional[list[str]] = None
    social_platforms: Optional[list[str]] = None


def _get_snapshot() -> dict:
    storage = Storage()
    try:
        raw_docs = storage.load_raw()
        clean_docs = storage.load_clean()
    finally:
        storage.close()

    raw_count = len(raw_docs)
    clean_count = len(clean_docs)
    rejected_count = max(0, raw_count - clean_count)
    validity_rate = round((clean_count / raw_count * 100), 1) if raw_count else 100.0
    trends = keyword_trends(clean_docs)

    return {
        "raw_count": raw_count,
        "clean_count": clean_count,
        "rejected_count": rejected_count,
        "validity_rate": validity_rate,
        "trends": trends,
        "documents": [
            {
                "title": d.title,
                "source": d.source,
                "url": d.url,
                "keywords": d.keywords,
                "content": d.content,
            }
            for d in clean_docs
        ],
    }


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/results")
def get_results():
    return _get_snapshot()


@app.post("/api/collect")
def post_collect(req: CollectRequest):
    t0 = time.perf_counter()
    run_id = f"run-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    started_at = datetime.now().strftime("%d/%m/%Y %H:%M")

    trends = run(
        keywords=req.keywords,
        theme=req.theme,
        urls=req.urls or None,
        source_types=req.source_types,
        custom_url_type=req.custom_url_type,
        social_platforms=req.social_platforms or None,
    )
    duration = round(time.perf_counter() - t0, 2)
    snapshot = _get_snapshot()

    return {
        "run": {
            "id": run_id,
            "started_at": started_at,
            "duration": f"{duration} s",
            "status": "Succès",
            "saved": snapshot["clean_count"],
            "rejected": snapshot["rejected_count"],
        },
        "trends": trends,
        "snapshot": snapshot,
    }


@app.get("/api/export/csv")
def export_csv():
    snapshot = _get_snapshot()
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["title", "source", "url", "keywords", "content"])
    writer.writeheader()
    for doc in snapshot["documents"]:
        writer.writerow(
            {
                "title": doc["title"],
                "source": doc["source"],
                "url": doc["url"],
                "keywords": ", ".join(doc["keywords"]),
                "content": doc["content"],
            }
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=veille_concurrentielle.csv"},
    )
