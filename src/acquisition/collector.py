import logging
import threading
import time
from urllib.parse import urlparse

import feedparser
from src.acquisition.arxiv import ARXIV_HOST, fetch_arxiv
from src.acquisition.crawler import is_allowed_by_robots
from src.acquisition.gdelt import SourceUnavailable, fetch_gdelt
from src.acquisition.scraper import scrape
from src.acquisition.social import fetch_mastodon
from src.common.models import RawDocument, Source

logger = logging.getLogger(__name__)

# Flux lus malgré leur robots.txt : exception décidée par le groupe (PR 19).
ROBOTS_EXCEPTIONS = ("news.google.com",)

GOOGLE_NEWS_HOST = "news.google.com"
GOOGLE_PAUSE = 2.0  # sans pause, Google News refuse une partie des recherches (erreur 503)
GOOGLE_WAITS = (5.0, 15.0)  # attentes avant de réessayer une recherche refusée
_google_lock = threading.Lock()
_last_google = 0.0


def service_of(source: Source) -> str:
    """Service partagé par plusieurs recherches : s'il refuse la première, les suivantes sont inutiles."""
    if source.type == "gdelt":
        return "gdelt"
    host = urlparse(source.url).netloc
    return host if host in (GOOGLE_NEWS_HOST, ARXIV_HOST) else source.url


def _read_feed(url: str):
    """Lit un flux ; pour Google News, espace les recherches et réessaie en cas de refus."""
    global _last_google
    if urlparse(url).netloc != GOOGLE_NEWS_HOST:
        return feedparser.parse(url)
    with _google_lock:
        for wait in (0.0, *GOOGLE_WAITS):
            time.sleep(max(wait, _last_google + GOOGLE_PAUSE - time.monotonic(), 0))
            feed = feedparser.parse(url)
            _last_google = time.monotonic()
            # Coupure ou page d'erreur : sans ce contrôle, elle passerait pour une recherche sans résultat.
            if feed.get("status") == 200 and not (feed.bozo and not feed.entries):
                return feed
    raise SourceUnavailable("Google News refuse la recherche ou ne répond pas")


def collect(source: Source) -> list[RawDocument]:
    """Documents d'une source ; liste vide si elle est illisible.

    GDELT, arXiv et Google News signalent leurs pannes avec SourceUnavailable, pour que la collecte prenne le relais.
    """
    if source.type == "gdelt":
        return fetch_gdelt(source.url, source.name)
    if source.type == "arxiv":
        return fetch_arxiv(source.url, source.name)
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
        feed = _read_feed(source.url)
        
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
    except SourceUnavailable:
        raise
    except Exception as e:
        logger.exception(f"Erreur critique lors de la collecte : {source.url}")
        return []