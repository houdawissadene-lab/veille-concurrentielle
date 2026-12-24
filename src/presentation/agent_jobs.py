"""Agents lancés en arrière-plan : un seul à la fois par projet, avec ses étapes visibles en direct.

L'état vit en mémoire : après un redémarrage de l'API, il faut relancer l'agent. Les résultats, eux, sont enregistrés.
"""
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from src.agents.ollama import ModelUnavailable

logger = logging.getLogger(__name__)

MAX_STEPS = 200


class Stopped(Exception):
    """Arrêt demandé par l'utilisateur."""


class AlreadyRunning(RuntimeError):
    pass


@dataclass
class Job:
    agent: str  # « recherche » ou « rapport »
    state: str = "en cours"  # puis « terminé », « arrêté » ou « échec »
    steps: list[str] = field(default_factory=list)
    error: str = ""
    started: float = field(default_factory=time.monotonic)
    seconds: int = 0
    stop: threading.Event = field(default_factory=threading.Event, repr=False)

    def step(self, text: str) -> None:
        """Note une étape ; c'est aussi là que l'agent s'arrête si on l'a demandé."""
        if self.stop.is_set():
            raise Stopped
        self.steps = [*self.steps, text][-MAX_STEPS:]

    def view(self) -> dict:
        seconds = self.seconds if self.state != "en cours" else round(time.monotonic() - self.started)
        return {"agent": self.agent, "state": self.state, "steps": self.steps, "error": self.error, "seconds": seconds}


_jobs: dict[str, Job] = {}
_lock = threading.Lock()


def current(project_id: str) -> Job | None:
    return _jobs.get(project_id)


def forget(project_id: str) -> None:
    """Projet supprimé : son agent s'arrête à la prochaine étape."""
    if job := _jobs.pop(project_id, None):
        job.stop.set()


def start(project_id: str, agent: str, work: Callable[[Job], None]) -> Job:
    with _lock:
        running = _jobs.get(project_id)
        if running and running.state == "en cours":
            raise AlreadyRunning
        job = _jobs[project_id] = Job(agent)

    def run():
        try:
            work(job)
            state = "terminé"
        except Stopped:
            state = "arrêté"
        except (ModelUnavailable, ValueError) as error:
            job.error, state = str(error), "échec"
        except Exception:
            logger.exception("L'agent a échoué")
            job.error, state = "L'agent a rencontré une erreur. Le détail est dans le terminal de l'API.", "échec"
        job.seconds = round(time.monotonic() - job.started)
        job.state = state

    threading.Thread(target=run, daemon=True, name=f"agent-{project_id}").start()
    return job
