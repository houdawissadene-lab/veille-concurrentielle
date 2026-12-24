import html
import re
import unicodedata

from bs4 import BeautifulSoup

from src.common.models import CleanDocument, RawDocument

INVISIBLE = re.compile(r"[\u00ad\u200b-\u200f\u2060\ufeff]")  # césure douce, espaces de largeur nulle
LINE_HYPHEN = re.compile(r"(?<=[a-zà-ÿ])-\s*\n\s*(?=[a-zà-ÿ])")  # « concur-\nrent » (PDF)


def clean_text(raw_text: str | None) -> str:
    """Nettoie du HTML, du texte brut, un PDF, un résultat d'OCR ou un tableau."""
    if not raw_text:
        return ""
    text = html.unescape(raw_text)
    text = unicodedata.normalize("NFKC", text)  # ligatures « ﬁ » -> « fi », espaces spéciaux
    text = INVISIBLE.sub("", text)
    text = LINE_HYPHEN.sub("", text)  # à faire avant de supprimer les retours à la ligne
    if "<" in text:  # inutile (et lent) d'analyser du HTML s'il n'y a pas de balise
        soup = BeautifulSoup(text, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = soup.get_text(separator=" ")
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_for_comparison(text: str) -> str:
    return re.sub(r"\s+", " ", clean_text(text).lower()).strip()


def find_keywords(text: str, keywords: list[str]) -> list[str]:
    return [k for k in keywords
            if re.search(rf"(?<!\w){re.escape(k)}(?!\w)", text, re.IGNORECASE)]


def process(docs: list[RawDocument], keywords: list[str]) -> list[CleanDocument]:
    unique = {}
    for d in docs:
        title, content = clean_text(d.title), clean_text(d.content)
        if not title and not content:
            continue
        unique[d.url or title.lower()] = CleanDocument(
            d.source, d.url, title, content, d.published,
            find_keywords(f"{title} {content}", keywords))
    return list(unique.values())