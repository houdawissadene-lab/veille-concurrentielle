"""Recherche d'articles dans GDELT (API DOC 2.0, gratuite et sans compte).

GDELT cherche dans le texte entier des articles des 3 derniers mois, mais ne renvoie que
le titre, l'adresse, le média et la date. Son usage est libre à condition de citer le
projet avec un lien : https://www.gdeltproject.org/
"""
import json
import logging
import re
import threading
import time
from datetime import datetime, timezone

import requests

from src.acquisition.crawler import USER_AGENT
from src.common.models import RawDocument

logger = logging.getLogger(__name__)

PAUSE = 6.0  # GDELT demande au plus une requête toutes les 5 secondes
ATTEMPTS = 2
TIMEOUT = 30

_lock = threading.Lock()
_last_request = 0.0


class SourceUnavailable(Exception):
    """La source n'a pas pu répondre ; le message est affiché à l'utilisateur."""


def _get(url: str) -> requests.Response:
    """Une requête à la fois, avec la pause demandée par GDELT."""
    global _last_request
    with _lock:
        wait = _last_request + PAUSE - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            return requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        finally:
            _last_request = time.monotonic()


def _published(seendate: str) -> str:
    try:
        return datetime.strptime(seendate, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).isoformat()
    except ValueError:
        return ""


def _title(article: dict) -> str:
    title = re.sub(r" +([,.])", r"\1", article["title"]).strip()  # GDELT écrit « mot , mot »
    return f"{title} - {article.get('domain') or 'GDELT'}"


def fetch_gdelt(url: str, source_name: str) -> list[RawDocument]:
    """Articles trouvés par GDELT, avec le média à la fin du titre comme dans Google News."""
    reason = ""
    for _ in range(ATTEMPTS):
        try:
            response = _get(url)
        except requests.RequestException as error:
            logger.warning("GDELT ne répond pas : %s", error)
            reason = "GDELT ne répond pas"
            continue
        if response.status_code == 429:
            reason = "GDELT limite le nombre de recherches"
            continue
        if response.status_code >= 400:
            reason = f"GDELT a renvoyé l'erreur {response.status_code}"
            continue
        try:
            articles = json.loads(response.text, strict=False).get("articles", [])
        except ValueError:
            # Les refus arrivent en texte simple avec le statut 200.
            logger.warning("Réponse de GDELT illisible : %s", response.text[:200])
            raise SourceUnavailable("GDELT a refusé cette recherche") from None
        return [RawDocument(source=source_name, url=a["url"], title=_title(a), content="",
                            published=_published(a.get("seendate", "")))
                for a in articles if a.get("url") and a.get("title")]
    raise SourceUnavailable(reason)
