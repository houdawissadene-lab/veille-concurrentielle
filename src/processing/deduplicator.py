import hashlib
from urllib.parse import urlparse, urlunparse
from src.processing.cleaner import normalize_for_comparison


def canonicalize_url(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url.strip())
    if not parsed.scheme or not parsed.netloc:
        return url.strip()
    cleaned = parsed._replace(
        scheme=parsed.scheme.lower(),
        netloc=parsed.netloc.lower(),
        fragment="",
    )
    return urlunparse(cleaned)


def compute_content_hash(title: str, body: str) -> str:
    combined = f"{normalize_for_comparison(title)} | {normalize_for_comparison(body)}"
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


class Deduplicator:
    def __init__(self) -> None:
        self._seen_hashes: set[str] = set()
        self._seen_urls: set[str] = set()

    def is_duplicate(self, content_hash: str, url: str | None = None) -> bool:
        canon_url = canonicalize_url(url)
        if content_hash in self._seen_hashes:
            return True
        if canon_url and canon_url in self._seen_urls:
            return True
        self._seen_hashes.add(content_hash)
        if canon_url:
            self._seen_urls.add(canon_url)
        return False