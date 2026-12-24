"""Couche 1 - Sources : construit la liste des sources d'une collecte à partir des
réglages de l'utilisateur (types, URLs, réseaux sociaux, mots-clés, concurrents)."""
import re
from pathlib import Path
from urllib.parse import urlencode, urlparse

from src.common.models import Source
from src.sources.registry import load_sources

MEDIA_FILE = Path("data/medias.json")

GDELT = "https://api.gdeltproject.org/api/v2/doc/doc"
GDELT_LANGUAGES = "(sourcelang:french OR sourcelang:english)"
GDELT_MIN_LETTERS = 3  # GDELT refuse toute la recherche si un mot est plus court (« AI »)

GOOGLE_NEWS = "https://news.google.com/rss/search"
NEWS_PERIOD = "when:90d"  # assez récent pour les tendances par semaine
MASTODON_INSTANCE = "https://mastodon.social"
MAX_QUERIES = 10  # par type de source, pour ne pas surcharger les sites

SOURCE_TYPES = ("rss", "html", "social_api")
SOCIAL_PLATFORMS = ("Mastodon",)
UNAVAILABLE_PLATFORMS = {
    "Reddit": "Indisponible : Reddit a arrêté ses flux RSS et n'accepte plus de nouvelles demandes d'accès à son API",
    "Bluesky": "Pas encore pris en charge : la recherche demande un compte",
}


def is_web_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def google_news_source(query: str, label: str, country: str = "MA") -> Source:
    params = urlencode({"q": f"{query} {NEWS_PERIOD}", "hl": "fr", "gl": country, "ceid": f"{country}:fr"})
    return Source(name=f"Google News : {label}", url=f"{GOOGLE_NEWS}?{params}", type="rss")


def is_gdelt_term(term: str) -> bool:
    """GDELT refuse les mots trop courts ; les termes en arabe passent par les recherches par domaine."""
    if re.search(r"[\u0600-\u06ff]", term):
        return False
    return all(len(word) >= GDELT_MIN_LETTERS for word in re.findall(r"\w+", term)) and bool(re.search(r"\w", term))


def gdelt_sources(keywords: list[str], competitors: list[str]) -> list[Source]:
    """Une recherche pour les concurrents et une pour les mots-clés : GDELT limite leur nombre."""
    sources = []
    for label, terms in (("concurrents", competitors), ("mots-clés", keywords)):
        words = [t.replace('"', "") for t in terms if is_gdelt_term(t)][:MAX_QUERIES]
        if not words:
            continue
        # Guillemets et parenthèses seulement s'ils servent, sinon GDELT refuse la recherche.
        parts = [f'"{w}"' if re.search(r"\W", w) else w for w in words]
        query = f"({' OR '.join(parts)})" if len(parts) > 1 else parts[0]
        params = urlencode({"query": f"{query} {GDELT_LANGUAGES}", "mode": "artlist", "format": "json",
                            "maxrecords": 250, "timespan": "3months", "sort": "hybridrel"})
        sources.append(Source(name=f"GDELT : {label}", url=f"{GDELT}?{params}", type="gdelt"))
    return sources


def news_sources(keywords: list[str], competitors: list[str], country: str = "MA") -> list[Source]:
    """Google News, en secours de GDELT : une recherche par concurrent (croisé avec les mots-clés), puis une par mot-clé."""
    any_keyword = " OR ".join(f'"{k}"' for k in keywords)
    sources = [google_news_source(f'"{c}" ({any_keyword})', c, country) for c in competitors]
    sources += [google_news_source(f'"{k}"', k, country) for k in keywords]
    return sources[:MAX_QUERIES]


def mastodon_sources(terms: list[str]) -> list[Source]:
    tags = dict.fromkeys(re.sub(r"\W", "", t).lower() for t in terms)
    return [Source(name=f"Mastodon : #{tag}", type="mastodon",
                   url=f"{MASTODON_INSTANCE}/api/v1/timelines/tag/{tag}?limit=40")
            for tag in tags if tag][:MAX_QUERIES]


def select_sources(keywords: list[str], competitors: list[str] = (), source_types: list[str] = ("rss",),
                   urls: list[str] = (), custom_url_type: str = "html",
                   social_platforms: list[str] = ()) -> list[Source]:
    """Sources déclarées dans sources.json + recherches et URLs choisies.

    Les fichiers d'exemple locaux ne servent que s'il n'y a aucune source web.
    """
    keywords, competitors = list(keywords), list(competitors)
    sources = [s for s in load_sources() if s.type in source_types]
    if "rss" in source_types:
        sources += gdelt_sources(keywords, competitors) + load_sources(MEDIA_FILE)
    if "social_api" in source_types and "Mastodon" in social_platforms:
        sources += mastodon_sources(competitors + keywords)
    sources += [Source(name=urlparse(u).netloc, url=u, type=custom_url_type)
                for u in urls if is_web_url(u)]
    web = [s for s in sources if is_web_url(s.url)]
    return list({s.url: s for s in (web or sources)}.values())
