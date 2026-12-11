import html
import re
from bs4 import BeautifulSoup


def clean_text(raw_text: str | None) -> str:
    if not raw_text:
        return ""
    unescaped = html.unescape(raw_text)
    soup = BeautifulSoup(unescaped, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator=" ")
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_for_comparison(text: str) -> str:
    return re.sub(r"\s+", " ", clean_text(text).lower()).strip()