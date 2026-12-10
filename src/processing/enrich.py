import hashlib
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from dateutil import parser

from src.processing.cleaner import find_keywords


def normalize_url(url):
    """Met l'URL sous une forme unique (sans paramètres de suivi utm_)."""
    if not url:
        return ""
    p = urlsplit(url.strip())
    q = [(k, v) for k, v in parse_qsl(p.query) if not k.startswith("utm_")]
    return urlunsplit((p.scheme.lower(), p.netloc.lower(),
                       p.path.rstrip("/"), urlencode(q), ""))


def doc_id(url, project_id="default"):
    """Identifiant stable, utilisé pour détecter les doublons."""
    texte = f"{project_id}|{normalize_url(url)}"
    return hashlib.sha256(texte.encode()).hexdigest()


def parse_date(s):
    """Convertit une date de n'importe quel format en format ISO."""
    try:
        return parser.parse(s).isoformat() if s else None
    except (ValueError, OverflowError):
        return None


def classify_topics(text, topics):
    """topics = {"pricing": ["prix", "tarif"], ...} (vient de la config)."""
    return [nom for nom, mots in topics.items() if find_keywords(text, mots)]