"""Articles scientifiques par l'API officielle d'arXiv (https://info.arxiv.org/help/api/).

L'API est ouverte aux programmes, avec une requête toutes les trois secondes au plus et une seule
connexion à la fois. Seuls le titre, le résumé, la date et le lien sont gardés, jamais le PDF.
"""
import logging
import threading
import time

import feedparser
import requests

from src.acquisition.crawler import USER_AGENT
from src.acquisition.gdelt import SourceUnavailable
from src.common.models import RawDocument

logger = logging.getLogger(__name__)

ARXIV_HOST = "export.arxiv.org"
PAUSE = 3.0  # délai demandé par arXiv

_lock = threading.Lock()
_last_call = float("-inf")


def fetch_arxiv(url: str, source_name: str) -> list[RawDocument]:
    global _last_call
    with _lock:
        time.sleep(max(_last_call + PAUSE - time.monotonic(), 0))
        try:
            response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
        except requests.RequestException as error:
            logger.warning("arXiv ne répond pas : %s", error)
            raise SourceUnavailable("arXiv ne répond pas") from None
        finally:
            _last_call = time.monotonic()
    if response.status_code != 200:
        raise SourceUnavailable(f"arXiv a renvoyé l'erreur {response.status_code}")
    feed = feedparser.parse(response.content)
    if feed.bozo and not feed.entries:
        raise SourceUnavailable("Réponse d'arXiv illisible")
    # Une recherche refusée arrive comme un article unique dont l'identifiant contient « api/errors ».
    if any("api/errors" in entry.get("id", "") for entry in feed.entries):
        logger.warning("arXiv a refusé la recherche : %s", feed.entries[0].get("summary", ""))
        raise SourceUnavailable("arXiv a refusé cette recherche")
    return [RawDocument(source=source_name, url=entry.link, title=" ".join(entry.title.split()),
                        content=" ".join(entry.get("summary", "").split()), published=entry.get("published", ""))
            for entry in feed.entries if entry.get("link") and entry.get("title")]
