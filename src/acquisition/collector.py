import logging
from urllib.parse import urlparse

import feedparser
from src.acquisition.crawler import is_allowed_by_robots
from src.acquisition.gdelt import fetch_gdelt
from src.acquisition.scraper import scrape
from src.acquisition.social import fetch_mastodon
from src.common.models import RawDocument, Source

logger = logging.getLogger(__name__)

# Flux lus malgré leur robots.txt : exception décidée par le groupe (PR 19).
ROBOTS_EXCEPTIONS = ("news.google.com",)

def collect(source: Source) -> list[RawDocument]:
    """Documents d'une source ; liste vide si elle est illisible.

    GDELT signale ses pannes avec SourceUnavailable, pour que la collecte prenne le relais.
    """
    if source.type == "gdelt":
        return fetch_gdelt(source.url, source.name)
    if source.type == "html":
        if not is_allowed_by_robots(source.url):
            logger.warning(f"Page interdite par robots.txt : {source.url}")
            return []
        page = scrape(source.url, source.name)
        return [page] if page else []
    if source.type == "mastodon":
        return fetch_mastodon(source.url, source.name)
    if source.type not in ("rss", "media"):
        logger.warning(f"Type de source non pris en charge : {source.type}")
        return []

    parsed = urlparse(source.url)
    if parsed.scheme in ("http", "https") and parsed.netloc not in ROBOTS_EXCEPTIONS \
            and not is_allowed_by_robots(source.url):
        logger.warning(f"Flux interdit par robots.txt : {source.url}")
        return []

    try:
        feed = feedparser.parse(source.url)
        
        if feed.bozo and not feed.entries:
            logger.error(f"Flux RSS invalide ou inaccessible : {source.url}")
            return []

        return [
            RawDocument(
                source=source.name,
                url=entry.get("link", ""),
                title=entry.get("title", ""),
                content=entry.get("summary", ""),
                published=entry.get("published", ""),
            )
            for entry in feed.entries
            if entry.get("link")
        ]
    except Exception as e:
        logger.exception(f"Erreur critique lors de la collecte : {source.url}")
        return []