"""Projets de veille : chacun garde ses réglages, son historique et ses documents.

L'identifiant du projet est le `watch_id` des documents dans le stockage.
"""
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from src.intelligence.facts import FactBody, fact_key, merge_facts, new_fact, upgrade_fact
from src.intelligence.opportunities import Analysis
from src.presentation.report_settings import ReportSettings
from src.sources.strategy import SearchDomain, Terms
from src.storage.database import Storage

# Les collectes faites avant les projets portent cet identifiant : elles restent dans le premier projet.
DEFAULT_ID = "web_ui"
MAX_RUNS = 20

# Lire puis réécrire un projet : une requête à la fois, sinon une collecte qui se termine
# et un réglage enregistré au même moment s'effaceraient l'un l'autre.
_lock = threading.RLock()


class ProjectSettings(BaseModel):
    """Réglages saisis dans l'écran Configurer.

    L'objectif et le thème sont seulement affichés : le pipeline ne les utilise pas.
    """
    goal: str = "Surveiller les concurrents et trouver des opportunités"
    theme: str = "Stratégie de prix"
    keywords: list[str] = Field(default_factory=list)
    competitors: list[str] = Field(default_factory=list)
    source_types: list[str] = Field(default_factory=lambda: ["rss", "html"])
    custom_url_type: Literal["html", "rss"] = "html"
    urls: list[str] = Field(default_factory=list)
    social_platforms: list[str] = Field(default_factory=list)
    # Recherches par domaine et par langue ; vide = seulement les mots-clés et les concurrents.
    domains: list[SearchDomain] = Field(default_factory=list, max_length=15)
    geography: Terms = Field(default_factory=dict)
    period_days: int = Field(default=90, ge=1, le=365)
    country: str = Field(default="MA", pattern="^[A-Z]{2}$")  # édition de Google News

    @field_validator("urls", "social_platforms", mode="before")
    @classmethod
    def none_is_empty(cls, value):
        return value or []

    @field_validator("keywords", "competitors", "urls")
    @classmethod
    def without_blanks(cls, values):
        return [v.strip() for v in values if v.strip()]


    @field_validator("domains")
    @classmethod
    def different_names(cls, domains):
        if len({d.name.casefold() for d in domains}) < len(domains):
            raise ValueError("Deux domaines portent le même nom.")
        return domains


class ProjectBody(ProjectSettings):
    name: str = Field(max_length=80)

    @field_validator("name")
    @classmethod
    def name_required(cls, value):
        if not value.strip():
            raise ValueError("Le nom du projet est obligatoire.")
        return value.strip()


class ProjectNotFound(KeyError):
    pass


class DuplicateName(ValueError):
    pass


class FactNotFound(KeyError):
    pass


class RunNotFound(KeyError):
    pass


def _new(body: ProjectBody, project_id: str) -> dict[str, Any]:
    return {"id": project_id, "created_at": datetime.now(timezone.utc).isoformat(),
            "runs": [], "facts": [], **body.model_dump()}


def public(project: dict[str, Any]) -> dict[str, Any]:
    """Projet envoyé au site : sans les faits ni le détail du journal, qui ont leurs propres adresses."""
    runs = [{**{k: v for k, v in r.items() if k != "queries"}, "logged": bool(r.get("queries"))}
            for r in project["runs"]]
    settings = {f: project[f] for f in ("geography", "period_days", "country") if f in project}
    settings["domains"] = [SearchDomain(**d).model_dump() for d in project.get("domains", [])]
    defaults = {"geography": {}, "period_days": 90, "country": "MA"}
    return {**{k: v for k, v in project.items() if k not in ("facts", "analysis", "report", "agent_report", "agent_search")}, **defaults, **settings, "runs": runs,
            "fact_count": len(project.get("facts", []))}


def list_projects(storage: Storage) -> list[dict[str, Any]]:
    """Tous les projets ; crée le premier si aucun n'existe."""
    with _lock:
        projects = storage.load_projects()
        if not projects:
            first = _new(ProjectBody(name="Mon premier projet"), DEFAULT_ID)
            storage.save_project(first)
            projects = [first]
        return [{**p, "facts": [upgrade_fact(f) for f in p.get("facts", [])]} for p in projects]


def get_project(storage: Storage, project_id: str) -> dict[str, Any]:
    for project in list_projects(storage):
        if project["id"] == project_id:
            return project
    raise ProjectNotFound(project_id)


def _check_name(storage: Storage, name: str, project_id: str | None = None) -> None:
    if any(p["name"].casefold() == name.casefold() and p["id"] != project_id
           for p in list_projects(storage)):
        raise DuplicateName(f"Un projet s'appelle déjà « {name} ».")


def create_project(storage: Storage, body: ProjectBody) -> dict[str, Any]:
    with _lock:
        _check_name(storage, body.name)
        project = _new(body, f"p_{uuid.uuid4().hex[:12]}")
        storage.save_project(project)
        return project


def update_project(storage: Storage, project_id: str, body: ProjectBody) -> dict[str, Any]:
    with _lock:
        project = get_project(storage, project_id)
        _check_name(storage, body.name, project_id)
        project = {**project, **body.model_dump()}
        storage.save_project(project)
        return project


def save_settings(storage: Storage, project_id: str, settings: ProjectSettings) -> None:
    """Enregistre les réglages utilisés par une collecte."""
    with _lock:
        values = settings.model_dump(include=set(ProjectSettings.model_fields))
        storage.save_project({**get_project(storage, project_id), **values})


def get_run(storage: Storage, project_id: str, run_id: str) -> dict[str, Any]:
    for run in get_project(storage, project_id)["runs"]:
        if run["id"] == run_id:
            return run
    raise RunNotFound(run_id)


def add_run(storage: Storage, project_id: str, run: dict[str, Any]) -> None:
    """Ajoute une collecte à l'historique du projet, la plus récente en premier."""
    with _lock:
        project = get_project(storage, project_id)
        storage.save_project({**project, "runs": [run, *project["runs"]][:MAX_RUNS]})


def get_facts(storage: Storage, project_id: str) -> list[dict[str, Any]]:
    return get_project(storage, project_id).get("facts", [])


def import_facts(storage: Storage, project_id: str, bodies: list[FactBody]) -> tuple[int, int]:
    """Ajoute ou remplace des faits ; renvoie (ajoutés, remplacés)."""
    with _lock:
        project = get_project(storage, project_id)
        facts, added, updated = merge_facts(project.get("facts", []), bodies)
        storage.save_project({**project, "facts": facts})
        return added, updated


def update_fact(storage: Storage, project_id: str, fact_id: str, body: FactBody) -> dict[str, Any]:
    with _lock:
        project = get_project(storage, project_id)
        facts = project.get("facts", [])
        if not any(f["id"] == fact_id for f in facts):
            raise FactNotFound(fact_id)
        fact = new_fact(body, fact_id)
        # Même mesure et même source qu'un autre fait : un seul doit rester.
        others = [f for f in facts if f["id"] != fact_id and fact_key(f) == fact_key(fact)]
        kept = [fact if f["id"] == fact_id else f for f in facts if f not in others]
        storage.save_project({**project, "facts": kept})
        return fact


def delete_fact(storage: Storage, project_id: str, fact_id: str) -> None:
    with _lock:
        project = get_project(storage, project_id)
        facts = [f for f in project.get("facts", []) if f["id"] != fact_id]
        if len(facts) == len(project.get("facts", [])):
            raise FactNotFound(fact_id)
        storage.save_project({**project, "facts": facts})


def get_analysis(storage: Storage, project_id: str) -> dict[str, Any]:
    """Notes, scénarios, risques et recommandations du projet ; vides au départ."""
    return get_project(storage, project_id).get("analysis") or Analysis().model_dump()


def save_analysis(storage: Storage, project_id: str, analysis: Analysis) -> dict[str, Any]:
    with _lock:
        saved = analysis.model_dump()
        storage.save_project({**get_project(storage, project_id), "analysis": saved})
        return saved


def get_report_settings(storage: Storage, project_id: str) -> dict[str, Any]:
    return get_project(storage, project_id).get("report") or ReportSettings().model_dump()


def save_report_settings(storage: Storage, project_id: str, settings: ReportSettings) -> dict[str, Any]:
    with _lock:
        saved = settings.model_dump()
        storage.save_project({**get_project(storage, project_id), "report": saved})
        return saved


def save_agent_result(storage: Storage, project_id: str, key: Literal["agent_report", "agent_search"],
                      value: dict[str, Any]) -> None:
    with _lock:
        storage.save_project({**get_project(storage, project_id), key: value})


def delete_project(storage: Storage, project_id: str) -> None:
    with _lock:
        get_project(storage, project_id)
        storage.delete_project(project_id)
