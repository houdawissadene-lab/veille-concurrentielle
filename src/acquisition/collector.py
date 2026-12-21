import logging
import feedparser
from src.acquisition.crawler import is_allowed_by_robots
from src.acquisition.scraper import scrape
from src.acquisition.social import fetch_mastodon
from src.common.models import RawDocument, Source

logger = logging.getLogger(__name__)

def collect(source: Source) -> list[RawDocument]:
    if source.type == "html":
        if not is_allowed_by_robots(source.url):
            logger.warning(f"Page interdite par robots.txt : {source.url}")
            return []
        page = scrape(source.url, source.name)
        return [page] if page else []
    if source.type == "mastodon":
        return fetch_mastodon(source.url, source.name)
    if source.type != "rss":
        logger.warning(f"Type de source non pris en charge : {source.type}")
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