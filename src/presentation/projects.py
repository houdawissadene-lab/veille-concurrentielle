"""Projets de veille : chacun garde ses réglages, son historique et ses documents.

L'identifiant du projet est le `watch_id` des documents dans le stockage.
"""
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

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

    @field_validator("urls", "social_platforms", mode="before")
    @classmethod
    def none_is_empty(cls, value):
        return value or []

    @field_validator("keywords", "competitors", "urls")
    @classmethod
    def without_blanks(cls, values):
        return [v.strip() for v in values if v.strip()]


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


def _new(body: ProjectBody, project_id: str) -> dict[str, Any]:
    return {"id": project_id, "created_at": datetime.now(timezone.utc).isoformat(),
            "runs": [], **body.model_dump()}


def list_projects(storage: Storage) -> list[dict[str, Any]]:
    """Tous les projets ; crée le premier si aucun n'existe."""
    with _lock:
        projects = storage.load_projects()
        if not projects:
            first = _new(ProjectBody(name="Mon premier projet"), DEFAULT_ID)
            storage.save_project(first)
            projects = [first]
        return projects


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
        values = {field: getattr(settings, field) for field in ProjectSettings.model_fields}
        storage.save_project({**get_project(storage, project_id), **values})


def add_run(storage: Storage, project_id: str, run: dict[str, Any]) -> None:
    """Ajoute une collecte à l'historique du projet, la plus récente en premier."""
    with _lock:
        project = get_project(storage, project_id)
        storage.save_project({**project, "runs": [run, *project["runs"]][:MAX_RUNS]})


def delete_project(storage: Storage, project_id: str) -> None:
    with _lock:
        get_project(storage, project_id)
        storage.delete_project(project_id)
