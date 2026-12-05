"""Formats d'échange entre les couches. Toute modification se décide en groupe."""
from dataclasses import dataclass, field


@dataclass
class Source:
    name: str
    url: str          # adresse web ou chemin d'un fichier local
    type: str = "rss"


@dataclass
class RawDocument:
    source: str
    url: str
    title: str
    content: str
    published: str = ""


@dataclass
class CleanDocument:
    source: str
    url: str
    title: str
    content: str
    published: str = ""
    keywords: list[str] = field(default_factory=list)
