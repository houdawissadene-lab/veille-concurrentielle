"""Couche 3 - Data Acquisition : collecte (RSS d'abord, crawling et scraping ensuite)."""
import feedparser

from src.common.models import RawDocument, Source


def collect(source: Source) -> list[RawDocument]:
    if source.type != "rss":
        raise ValueError(f"Type de source non pris en charge : {source.type}")
    feed = feedparser.parse(source.url)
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
