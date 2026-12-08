"""Couche 4 - Data Processing : nettoyage, déduplication, enrichissement."""
import html
import re

from src.common.models import CleanDocument, RawDocument

_SCRIPT_STYLE = re.compile(r"<(script|style)\b[^>]*>.*?</\1\s*>", re.S | re.I)
_TAGS = re.compile(r"<[^>]+>")


def clean_text(text: str | None) -> str:
    """Retire HTML, scripts et espaces en trop. Accepte None."""
    if not text:
        return ""
    text = html.unescape(text)
    text = _SCRIPT_STYLE.sub(" ", text)
    text = _TAGS.sub(" ", text)
    return " ".join(text.split())


def find_keywords(text: str, keywords: list[str]) -> list[str]:
    """Mots-clés présents dans le texte (mot entier, sans tenir compte de la casse)."""
    low = text.lower()
    return [
        k for k in keywords
        if k and re.search(rf"(?<!\w){re.escape(k.lower())}(?!\w)", low)
    ]


def _dedup_key(url: str, title: str) -> str:
    return url.strip() if url and url.strip() else "titre:" + title.lower()


def process(docs: list[RawDocument], keywords: list[str]) -> list[CleanDocument]:
    result: dict[str, CleanDocument] = {}
    for d in docs:
        title, content = clean_text(d.title), clean_text(d.content)
        if not title and not content:
            continue  # document vide : ignoré
        found = find_keywords(f"{title} {content}", keywords)
        key = _dedup_key(d.url, title)
        result[key] = CleanDocument(d.source, d.url, title, content, d.published, found)
    return list(result.values())