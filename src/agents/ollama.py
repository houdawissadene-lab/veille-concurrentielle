"""Accès au modèle de langage local (Ollama) : gratuit, sans clé, et rien ne quitte l'ordinateur."""
import json
from dataclasses import dataclass
from typing import Any, Protocol

import requests

URL = "http://127.0.0.1:11434"
# Du plus adapté au plus léger ; le premier installé est proposé.
PREFERRED = ("llama3.2:latest", "llama3.2:3b", "llama3.2:1b")
STATUS_TIMEOUT = 3
ANSWER_TIMEOUT = 300  # un ordinateur sans carte graphique peut être lent


class ModelUnavailable(RuntimeError):
    """Ollama est absent, arrêté ou trop lent : l'application continue sans lui."""


class BadAnswer(ValueError):
    """Le modèle a répondu, mais sa réponse est inutilisable."""


class Model(Protocol):
    name: str

    def ask(self, instructions: str, question: str, schema: dict[str, Any]) -> dict[str, Any]: ...


@dataclass
class OllamaModel:
    name: str

    def ask(self, instructions: str, question: str, schema: dict[str, Any]) -> dict[str, Any]:
        """Réponse JSON conforme au schéma. Température nulle : la même question donne presque la même réponse."""
        body = {"model": self.name, "stream": False, "format": schema,
                "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 700},
                "messages": [{"role": "system", "content": instructions}, {"role": "user", "content": question}]}
        try:
            response = requests.post(f"{URL}/api/chat", json=body, timeout=ANSWER_TIMEOUT)
        except requests.Timeout:
            raise ModelUnavailable("Ollama met trop de temps à répondre.") from None
        except requests.RequestException:
            raise ModelUnavailable("Ollama ne répond plus.") from None
        if response.status_code != 200:
            raise ModelUnavailable(f"Ollama a refusé la demande (erreur {response.status_code}).")
        try:
            answer = json.loads(response.json()["message"]["content"])
        except (ValueError, KeyError, TypeError):
            raise BadAnswer("La réponse du modèle n'est pas lisible.") from None
        if not isinstance(answer, dict):
            raise BadAnswer("La réponse du modèle n'a pas la forme attendue.")
        return answer


def installed_models() -> list[str] | None:
    """Modèles installés, le plus adapté en premier ; None si Ollama ne répond pas."""
    try:
        response = requests.get(f"{URL}/api/tags", timeout=STATUS_TIMEOUT)
        names = [m["name"] for m in response.json()["models"]]
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None
    return sorted(names, key=lambda n: (PREFERRED.index(n) if n in PREFERRED else len(PREFERRED), n))
