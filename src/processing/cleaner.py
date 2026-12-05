"""Couche 4 - Data Processing : nettoyage, déduplication, enrichissement."""
import html
import re

from src.common.models import CleanDocument, RawDocument


def clean_text(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html.unescape(text))
    return " ".join(text.split())


def process(docs: list[RawDocument], keywords: list[str]) -> list[CleanDocument]:
    result = {}
    for d in docs:
        title, content = clean_text(d.title), clean_text(d.content)
        text = f"{title} {content}".lower()
        found = [k for k in keywords if re.search(rf"\b{re.escape(k.lower())}\b", text)]
        result[d.url] = CleanDocument(d.source, d.url, title, content, d.published, found)
    return list(result.values())
