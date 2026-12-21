import logging
from datetime import datetime, timedelta, timezone

import requests
from bs4 import BeautifulSoup

from src.common.models import RawDocument

logger = logging.getLogger(__name__)

MAX_AGE_DAYS = 90  # un hashtag peu utilisé renvoie parfois des messages très anciens


def fetch_mastodon(url: str, source_name: str = "mastodon") -> list[RawDocument]:
    """Messages publics d'un hashtag Mastodon (API ouverte, sans compte).

    L'auteur n'est pas conservé : seul le contenu sert à la veille.
    """
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        oldest = (datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)).isoformat()
        documents = []
        for status in response.json():
            text = BeautifulSoup(status.get("content") or "", "html.parser").get_text(" ", strip=True)
            if not text or not status.get("url") or (status.get("created_at") or "") < oldest:
                continue
            title = text if len(text) <= 80 else text[:80].rsplit(" ", 1)[0] + "..."
            documents.append(RawDocument(source=source_name, url=status["url"], title=title,
                                         content=text, published=status.get("created_at") or ""))
        return documents
    except Exception:
        logger.exception(f"Erreur lors de la lecture de Mastodon : {url}")
        return []
