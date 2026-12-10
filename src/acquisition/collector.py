import logging
import feedparser

from src.common.models import RawDocument, Source

logger = logging.getLogger(__name__)

def collect(source: Source) -> list[RawDocument]:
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
