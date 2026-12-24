"""API REST de la couche Présentation, utilisée par le frontend Next.js (dossier frontend/).

Lancement : uvicorn src.presentation.api:app --reload --port 8000
"""
import logging
import os
import threading
import time
from datetime import datetime
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from src.intelligence.facts import CATEGORIES, CONFIDENCES, FactBody, ImportRefused, error_text, facts_from_csv, facts_to_csv
from src.intelligence.opportunities import Analysis, ranking, scenario_volumes
from src.pipeline import run
from src.common.models import Source as WebSource
from src.sources.registry import load_sources
from src.sources.selection import (SOCIAL_PLATFORMS, SOURCE_TYPES, UNAVAILABLE_PLATFORMS,
                                   is_gdelt_term, is_web_url, select_sources)
from src.sources.strategy import Language, Terms, domain_sources, load_templates, suggest_domains, template_analysis, template_facts_csv
from src.agents.ollama import OllamaModel, installed_models
from src.agents.report_agent import ReportAgent
from src.agents.search_agent import SearchAgent
from src.presentation import agent_jobs, projects, run_log, services
from src.presentation.alerts import LEVELS, AlertRules, alerts_to_dicts, evaluate_alerts
from src.presentation.projects import DEFAULT_ID, ProjectBody, ProjectSettings
from src.presentation.ci_report import build_report, report_evidence, report_pdf
from src.presentation.report_settings import ReportSettings
from src.presentation.reports import build_pdf, documents_to_csv, filter_documents, report_filename

logger = logging.getLogger(__name__)

app = FastAPI(title="Radar Marché API", version="1.0.0")

FRONTEND_ORIGINS = os.getenv(
    "FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in FRONTEND_ORIGINS if o.strip()],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc: RequestValidationError):
    """Pour un fait, un message lisible à la place du détail technique."""
    if not request.url.path.startswith(("/api/facts", "/api/analysis", "/api/report-settings")):
        return await request_validation_exception_handler(request, exc)
    errors = [{**e, "loc": e["loc"][1:]} for e in exc.errors() if e["loc"][0] == "body"] or exc.errors()
    return JSONResponse(status_code=422, content={"detail": error_text(errors)})


Source = Literal["stockage", "demo"]


class CollectRequest(ProjectSettings):
    """Réglages du projet au moment de la collecte ; ils sont enregistrés dans le projet."""
    project_id: str = DEFAULT_ID


# Une collecte réécrit le fichier local à la fin : une seule à la fois, et pas de suppression pendant.
_data_lock = threading.Lock()


def existing_project(project_id: str = DEFAULT_ID) -> str:
    """Vérifie que le projet demandé existe."""
    with services.open_storage() as storage:
        try:
            return projects.get_project(storage, project_id)["id"]
        except projects.ProjectNotFound as exc:
            raise HTTPException(status_code=404, detail="Ce projet n'existe pas.") from exc


ProjectId = Annotated[str, Depends(existing_project)]


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/projects")
def get_projects():
    return services.projects_with_counts()


@app.post("/api/projects", status_code=201)
def post_project(body: ProjectBody):
    with services.open_storage() as storage:
        try:
            return {**projects.public(projects.create_project(storage, body)), "document_count": 0}
        except projects.DuplicateName as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.put("/api/projects/{project_id}")
def put_project(project_id: ProjectId, body: ProjectBody):
    with services.open_storage() as storage:
        try:
            project = projects.update_project(storage, project_id, body)
            return {**projects.public(project), "document_count": len(services.load_bundles(storage, project_id))}
        except projects.DuplicateName as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/templates")
def get_templates():
    """Modèles de projet prêts à l'emploi (dossier data/modeles)."""
    return [{"id": key, "name": t["name"], "description": t["description"],
             "domains": [d["name"] for d in t["domains"]]} for key, t in load_templates().items()]


@app.post("/api/templates/{template_id}", status_code=201)
def post_from_template(template_id: str):
    """Crée un projet à partir d'un modèle, avec ses recherches et ses premiers faits."""
    template = load_templates().get(template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Ce modèle n'existe pas.")
    facts = facts_from_csv(template_facts_csv(template_id))
    with services.open_storage() as storage:
        try:
            project = projects.create_project(storage, ProjectBody(**template))
        except projects.DuplicateName as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        projects.import_facts(storage, project["id"], facts)
        if analysis := template_analysis(template_id):
            projects.save_analysis(storage, project["id"], Analysis(**analysis))
        projects.save_report_settings(storage, project["id"], ReportSettings(**template.get("report", {})))
        return {**projects.public(projects.get_project(storage, project["id"])), "document_count": 0}


@app.delete("/api/projects/{project_id}", status_code=204)
def delete_project(project_id: ProjectId):
    """Supprime le projet et toutes ses données collectées."""
    with _data_lock, services.open_storage() as storage:
        projects.delete_project(storage, project_id)
    agent_jobs.forget(project_id)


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
    short = [t for t in req.keywords + req.competitors if not is_gdelt_term(t)]
    if "rss" in req.source_types and short:
        ignored.append(f"{', '.join(short)} dans GDELT (mot de moins de 3 lettres ou en arabe)")
    if "social_api" in req.source_types:
        platforms = [p for p in req.social_platforms if p not in SOCIAL_PLATFORMS]
        if platforms:
            ignored.append(f"réseaux sociaux {', '.join(platforms)}")
    bad_urls = [u for u in req.urls if not is_web_url(u)]
    if bad_urls:
        ignored.append(f"URLs invalides {', '.join(bad_urls)}")
    return ignored


@app.get("/api/results")
def get_results(project_id: ProjectId):
    return services.snapshot(project_id=project_id)


@app.get("/api/dashboard")
def get_dashboard(project_id: ProjectId, source: Source = "stockage"):
    return services.dashboard(source, project_id=project_id)


@app.post("/api/collect")
def post_collect(req: CollectRequest):
    keywords, competitors = req.keywords, req.competitors
    if not keywords:
        raise HTTPException(status_code=422, detail="Saisissez au moins un mot-clé.")
    sources = domain_sources(req.domains, req.geography, req.period_days, req.country) if "rss" in req.source_types else []
    sources += select_sources(
        keywords, competitors, source_types=req.source_types, urls=req.urls,
        custom_url_type=req.custom_url_type, social_platforms=req.social_platforms)
    return _collect(req, sources)


class DomainRequest(BaseModel):
    market: Terms
    competitors: list[str] = []


@app.post("/api/domains/suggest")
def post_suggested_domains(req: DomainRequest):
    """Domaines de recherche de départ pour un marché, à relire avant de les enregistrer."""
    if not any(w.strip() for words in req.market.values() for w in words):
        raise HTTPException(status_code=422, detail="Donnez au moins un mot qui décrit le marché.")
    return suggest_domains(req.market, [c.strip() for c in req.competitors if c.strip()])


@app.get("/api/runs/{run_id}")
def get_run(run_id: str, project_id: ProjectId):
    """Journal d'une collecte : recherches exactes et comparaison avec la précédente."""
    with services.open_storage() as storage:
        entry = _find_run(storage, project_id, run_id)
        runs = projects.get_project(storage, project_id)["runs"]
        changes = run_log.compare(entry, runs, storage.load_bundles(project_id)) if entry.get("queries") else None
    queries = [{k: v for k, v in q.items() if k != "document_ids"} for q in entry.get("queries", [])]
    return {**entry, "queries": queries, "changes": changes}


@app.post("/api/runs/{run_id}/replay")
def replay_run(run_id: str, project_id: ProjectId):
    """Relance exactement les recherches d'une collecte passée, avec les réglages actuels du projet."""
    with services.open_storage() as storage:
        entry = _find_run(storage, project_id, run_id)
        project = projects.get_project(storage, project_id)
    if not entry.get("queries"):
        raise HTTPException(status_code=422, detail="Cette collecte date d'avant le journal des recherches.")
    if not project["keywords"]:
        raise HTTPException(status_code=422, detail="Saisissez au moins un mot-clé.")
    req = CollectRequest(**{**project, "project_id": project_id})
    return _collect(req, run_log.replay_sources(entry), replay_of=run_id)


def _find_run(storage, project_id: str, run_id: str) -> dict:
    try:
        return projects.get_run(storage, project_id, run_id)
    except projects.RunNotFound as exc:
        raise HTTPException(status_code=404, detail="Cette collecte n'est plus dans l'historique.") from exc


def _collect(req: CollectRequest, sources: list[WebSource], replay_of: str | None = None) -> dict:
    """Interroge les sources données, puis enregistre la collecte et son journal."""
    keywords, competitors = req.keywords, req.competitors
    t0 = time.perf_counter()
    started = datetime.now()
    source_counts: list[dict] = []
    with _data_lock:
        project_id = existing_project(req.project_id)
        with services.open_storage() as storage:
            projects.save_settings(storage, project_id, req)
        try:
            source_counts = run(keywords, sources=sources, competitors=competitors, watch_id=project_id,
                                country=req.country)
            status = "Succès"
        except Exception:
            logger.exception("Échec de la collecte")
            status = "Échec"
        snap = services.snapshot(project_id=project_id)
        saved = sum(s["saved"] for s in source_counts)
        run_info = {
            "id": f"run-{started.strftime('%Y%m%d-%H%M%S')}",
            "started_at": started.strftime("%d/%m/%Y %H:%M"),
            "duration": f"{round(time.perf_counter() - t0, 2)} s",
            "status": status,
            "keywords": keywords,
            "competitors": competitors,
            "saved": saved,
            "rejected": sum(s["documents"] for s in source_counts) - saved,
        }
        if replay_of:
            run_info["replay_of"] = replay_of
        with services.open_storage() as storage:
            projects.add_run(storage, project_id, {**run_info, **run_log.log_entry(source_counts)})
    ignored = _ignored_settings(req)
    if ignored:
        logger.warning("Réglages ignorés : %s", ", ".join(ignored))
    logger.info("Collecte terminée (%s)", status)
    return {
        "run": {**run_info, "logged": bool(source_counts)},
        "trends": snap["trends"],
        "snapshot": snap,
        "keywords": keywords,
        "keyword_matches": services.keyword_matches(snap["documents"], keywords),
        "ignored_settings": ignored,
        "sources": [{k: v for k, v in s.items() if k != "record_ids"} for s in source_counts],
    }


# =============== faits sourcés ===============

class FactsImport(BaseModel):
    csv: str


@app.get("/api/facts")
def get_facts(project_id: ProjectId):
    with services.open_storage() as storage:
        return {"facts": projects.get_facts(storage, project_id),
                "categories": CATEGORIES, "confidences": CONFIDENCES}


@app.post("/api/facts", status_code=201)
def post_fact(body: FactBody, project_id: ProjectId):
    """Ajoute un fait ; la même mesure dans la même source est remplacée."""
    with services.open_storage() as storage:
        try:
            added, updated = projects.import_facts(storage, project_id, [body])
        except ImportRefused as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"added": added, "updated": updated}


@app.put("/api/facts/{fact_id}")
def put_fact(fact_id: str, body: FactBody, project_id: ProjectId):
    with services.open_storage() as storage:
        try:
            return projects.update_fact(storage, project_id, fact_id, body)
        except projects.FactNotFound as exc:
            raise HTTPException(status_code=404, detail="Ce fait n'existe pas.") from exc


@app.delete("/api/facts/{fact_id}", status_code=204)
def delete_fact(fact_id: str, project_id: ProjectId):
    with services.open_storage() as storage:
        try:
            projects.delete_fact(storage, project_id, fact_id)
        except projects.FactNotFound as exc:
            raise HTTPException(status_code=404, detail="Ce fait n'existe pas.") from exc


@app.post("/api/facts/import")
def post_facts_import(body: FactsImport, project_id: ProjectId):
    """Importe un CSV : tout le fichier est accepté, ou rien."""
    with services.open_storage() as storage:
        try:
            added, updated = projects.import_facts(storage, project_id, facts_from_csv(body.csv))
        except ImportRefused as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"added": added, "updated": updated}


@app.get("/api/export/facts")
def export_facts(project_id: ProjectId):
    with services.open_storage() as storage:
        text = facts_to_csv(projects.get_facts(storage, project_id))
    return Response(content=text.encode("utf-8-sig"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=faits.csv"})


def _rules(threshold: float, levels: list[str] | None) -> AlertRules:
    try:
        return AlertRules(threshold_pct=threshold, enabled_levels=tuple(levels or LEVELS))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/alerts")
def get_alerts(project_id: ProjectId,
               source: Source = "stockage",
               threshold: float = Query(10.0, ge=0, le=1000, description="Seuil de variation en %"),
               level: list[str] | None = Query(None, description="Niveaux affichés")):
    rules = _rules(threshold, level)
    dashboard = services.dashboard(source, project_id=project_id)
    alerts = evaluate_alerts(dashboard["weekly_keyword_changes"], rules, week=dashboard["reference_week"]) \
        if dashboard["reference_week"] else []
    return {"source": source, "threshold_pct": rules.threshold_pct,
            "week": dashboard["reference_week"], "current_week": dashboard["current_week"],
            "levels": list(rules.enabled_levels), "alerts": alerts_to_dicts(alerts)}


@app.get("/api/export/csv")
def export_csv(project_id: ProjectId, source: str | None = None, keyword: str | None = None,
               since: str | None = None):
    docs = filter_documents(services.snapshot(project_id=project_id)["documents"], source=source,
                            keyword=keyword, since=since)
    filename = f"veille_{datetime.now().strftime('%Y%m%d')}.csv"
    logger.info("Export CSV : %d lignes", len(docs))
    return Response(
        content=documents_to_csv(docs).encode("utf-8-sig"),  # BOM : accents lisibles dans Excel
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@app.get("/api/export/pdf")
def export_pdf(project_id: ProjectId,
               project: str = Query("Veille concurrentielle", max_length=80),
               source: Source = "stockage",
               threshold: float = Query(10.0, ge=0, le=1000)):
    dashboard = services.dashboard(source, project_id=project_id)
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


# =============== opportunités et rapport en 10 parties ===============

def _analysis_view(storage, project_id: str) -> dict:
    analysis, facts = projects.get_analysis(storage, project_id), projects.get_facts(storage, project_id)
    return {"analysis": analysis, "ranking": [{"name": s["name"], "total": s["total"]} for s in ranking(analysis)],
            "scenarios": scenario_volumes(analysis, facts)}


@app.get("/api/analysis")
def get_analysis(project_id: ProjectId):
    with services.open_storage() as storage:
        return _analysis_view(storage, project_id)


@app.put("/api/analysis")
def put_analysis(body: Analysis, project_id: ProjectId):
    """Enregistre les notes et renvoie le classement et les volumes recalculés."""
    with services.open_storage() as storage:
        projects.save_analysis(storage, project_id, body)
        return _analysis_view(storage, project_id)


@app.get("/api/report-settings")
def get_report_settings(project_id: ProjectId):
    with services.open_storage() as storage:
        return projects.get_report_settings(storage, project_id)


@app.put("/api/report-settings")
def put_report_settings(body: ReportSettings, project_id: ProjectId):
    with services.open_storage() as storage:
        return projects.save_report_settings(storage, project_id, body)


def _report(project_id: str) -> dict:
    with services.open_storage() as storage:
        project = projects.get_project(storage, project_id)
        return build_report(project, services.dashboard(storage=storage, project_id=project_id),
                            services.load_bundles(storage, project_id))


@app.get("/api/report")
def get_report(project_id: ProjectId):
    """Rapport de veille en 10 parties, pour l'afficher sur le site."""
    return _report(project_id)


@app.get("/api/export/report")
def export_report(project_id: ProjectId):
    report = _report(project_id)
    name = report["title"].removeprefix("Rapport de veille : ")
    return Response(content=report_pdf(report), media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename={report_filename(name + ' 10 parties')}"})


# =============== agents IA ===============

class SearchAgentRequest(BaseModel):
    model: str = ""  # vide : règles fixes, sans modèle
    languages: list[Language] = Field(default=["fr"], min_length=1)


class ReportAgentRequest(BaseModel):
    model: str = Field(min_length=1)


class ReviewRequest(BaseModel):
    reviewed: bool


def _model(name: str) -> OllamaModel:
    models = installed_models()
    if models is None:
        raise HTTPException(status_code=503, detail="Ollama ne répond pas. Ouvrez Ollama, puis réessayez.")
    if name not in models:
        raise HTTPException(status_code=422, detail=f"Le modèle « {name} » n'est pas installé.")
    return OllamaModel(name)


def _start_agent(project_id: str, agent: str, work) -> dict:
    try:
        return agent_jobs.start(project_id, agent, work).view()
    except agent_jobs.AlreadyRunning:
        raise HTTPException(status_code=409, detail="Un agent travaille déjà sur ce projet.") from None


@app.get("/api/agents")
def get_agents(project_id: ProjectId):
    """État d'Ollama, agent en cours et derniers résultats du projet."""
    with services.open_storage() as storage:
        project = projects.get_project(storage, project_id)
        evidence = _evidence(storage, project)
    draft = project.get("agent_report")
    if draft:
        links = {e.ref: {"text": e.text, "url": e.url} for items in evidence.values() for e in items}
        draft = {**draft, "statements": [{**s, "sources": [links[r] for r in s["refs"] if r in links]}
                                         for s in draft["statements"]]}
    job = agent_jobs.current(project_id)
    return {"models": installed_models(), "job": job.view() if job else None, "search": project.get("agent_search"),
            "report": draft, "evidence_count": sum(map(len, evidence.values()))}


def _evidence(storage, project: dict) -> dict:
    return report_evidence(project, services.dashboard(storage=storage, project_id=project["id"]),
                           services.load_bundles(storage, project["id"]))


@app.post("/api/agents/search", status_code=202)
def start_search_agent(req: SearchAgentRequest, project_id: ProjectId):
    """Construit et essaie les recherches du projet. Le résultat est une proposition : rien n'est appliqué."""
    from src.acquisition.collector import collect
    with services.open_storage() as storage:
        settings = ProjectSettings(**projects.get_project(storage, project_id))
    market_domain = next((d for d in settings.domains if d.report_section == "marche" and any(d.terms.values())), None)
    market = market_domain.terms if market_domain else {"fr": settings.keywords}
    if not any(market.values()):
        raise HTTPException(status_code=422, detail="Saisissez au moins un mot-clé dans Configurer.")
    model = _model(req.model) if req.model else None

    def work(job):
        agent = SearchAgent(market, settings.competitors, settings.geography, settings.country, settings.period_days,
                            search=collect, model=model, report=job.step, goal=settings.goal)
        plan = agent.run(req.languages, settings.domains)
        with services.open_storage() as storage:
            projects.save_agent_result(storage, project_id, "agent_search", {
                **plan.model_dump(), "generated_at": datetime.now().strftime("%d/%m/%Y %H:%M")})

    return _start_agent(project_id, "recherche", work)


@app.post("/api/agents/report", status_code=202)
def start_report_agent(req: ReportAgentRequest, project_id: ProjectId):
    """Rédige la synthèse du rapport ; chaque phrase est contrôlée contre ses sources avant d'être gardée."""
    model = _model(req.model)
    with services.open_storage() as storage:
        project = projects.get_project(storage, project_id)
        evidence = _evidence(storage, project)
    if not any(evidence.values()):
        raise HTTPException(status_code=422, detail="Aucune preuve : saisissez des faits ou lancez une collecte d'abord.")

    def work(job):
        draft = ReportAgent(model, project["goal"], evidence, report=job.step).run()
        with services.open_storage() as storage:
            projects.save_agent_result(storage, project_id, "agent_report", draft.model_dump())

    return _start_agent(project_id, "rapport", work)


@app.post("/api/agents/stop", status_code=204)
def stop_agent(project_id: ProjectId):
    if job := agent_jobs.current(project_id):
        job.stop.set()


def _draft(storage, project_id: str) -> dict:
    draft = projects.get_project(storage, project_id).get("agent_report")
    if not draft:
        raise HTTPException(status_code=404, detail="L'agent n'a encore rien rédigé pour ce projet.")
    return draft


@app.put("/api/agents/report/review", status_code=204)
def review_draft(req: ReviewRequest, project_id: ProjectId):
    with services.open_storage() as storage:
        projects.save_agent_result(storage, project_id, "agent_report", {**_draft(storage, project_id), "reviewed": req.reviewed})


@app.delete("/api/agents/report/{statement_id}", status_code=204)
def delete_statement(statement_id: str, project_id: ProjectId):
    """Retire une phrase du rapport après relecture."""
    with services.open_storage() as storage:
        draft = _draft(storage, project_id)
        kept = [s for s in draft["statements"] if s["id"] != statement_id]
        if len(kept) == len(draft["statements"]):
            raise HTTPException(status_code=404, detail="Cette phrase n'existe plus.")
        projects.save_agent_result(storage, project_id, "agent_report", {**draft, "statements": kept})
