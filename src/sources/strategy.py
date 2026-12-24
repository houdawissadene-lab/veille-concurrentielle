"""Couche 1 - Sources : stratégie de recherche par domaine (marché, recharge, réglementation…).

Chaque domaine donne une recherche Google News par langue : groupes de mots reliés par OR,
croisés avec un contexte et un pays, sur une période donnée.
"""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode

from pydantic import BaseModel, Field, field_validator

from src.common.models import Source
from src.sources.selection import GOOGLE_NEWS

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "data" / "modeles"
ARXIV = "https://export.arxiv.org/api/query"
ARXIV_RESULTS = 30
MAX_SEARCHES = 30  # Google News refuse les recherches trop nombreuses

# Partie du rapport où sortent les articles d'un domaine.
Section = Literal["", "marche", "concurrents", "technologie", "clients", "reglementation"]
SECTION_BY_NAME = {"marché": "marche", "concurrents": "concurrents", "concurrence": "concurrents",
                   "technologie": "technologie", "innovation": "technologie", "clients": "clients",
                   "réglementation": "reglementation"}

Language = Literal["fr", "en", "ar"]
LANGUAGES: tuple[Language, ...] = ("fr", "en", "ar")
Terms = dict[Language, list[str]]


def _without_blanks(terms: Terms) -> Terms:
    return {lang: [w.strip() for w in words if w.strip()] for lang, words in terms.items()}


class SearchDomain(BaseModel):
    """Un domaine de veille : l'article doit citer un des `terms`, et un mot du `context` s'il y en a."""
    name: str = Field(min_length=1, max_length=60)
    terms: Terms = Field(default_factory=dict)
    context: Terms = Field(default_factory=dict)
    use_geography: bool = True
    use_arxiv: bool = False  # cherche aussi les mots anglais dans les résumés d'arXiv
    section: Section = ""  # vide : déduite du nom


    @property
    def report_section(self) -> str:
        return self.section or SECTION_BY_NAME.get(self.name.casefold(), "")

    _clean = field_validator("terms", "context")(_without_blanks)


@dataclass
class SearchSource(Source):
    """Source qui garde la recherche exacte, pour le journal et la relance."""
    domain: str = ""
    language: str = ""
    query: str = ""


def _group(words: list[str]) -> str:
    return "(" + " OR ".join(f'"{w}"' for w in (word.replace('"', "") for word in words)) + ")"


def build_query(domain: SearchDomain, language: Language, geography: Terms, period_days: int) -> str:
    groups = [domain.terms[language]]
    if domain.context.get(language):
        groups.append(domain.context[language])
    if domain.use_geography and geography.get(language):
        groups.append(geography[language])
    return " ".join([*map(_group, groups), f"when:{period_days}d"])


def build_arxiv_query(domain: SearchDomain) -> str:
    """Mots anglais du domaine, cherchés dans les résumés. Le pays est ignoré : la recherche est mondiale."""
    groups = [g for g in (domain.terms.get("en"), domain.context.get("en")) if g]
    return " AND ".join("(" + " OR ".join(f'abs:"{w}"' for w in (word.replace('"', "") for word in words)) + ")"
                        for words in groups)


def _arxiv_source(domain: SearchDomain) -> SearchSource:
    query = build_arxiv_query(domain)
    params = urlencode({"search_query": query, "sortBy": "submittedDate", "sortOrder": "descending",
                        "max_results": ARXIV_RESULTS})
    return SearchSource(name=f"arXiv : {domain.name}", type="arxiv", url=f"{ARXIV}?{params}",
                        domain=domain.name, language="en", query=query)


# Mots valables pour presque tous les marchés : ils sont croisés avec les mots du marché étudié.
USUAL_DOMAINS: list[tuple[str, Section, Terms]] = [
    ("Technologie", "technologie", {
        "fr": ["technologie", "nouveau procédé", "nouvelle génération", "performance"],
        "en": ["technology", "new process", "next generation", "performance"], "ar": ["تكنولوجيا", "تقنية"]}),
    ("Innovation", "technologie", {
        "fr": ["innovation", "brevet", "start-up", "recherche et développement"],
        "en": ["innovation", "patent", "startup", "research and development"], "ar": ["ابتكار", "براءة اختراع"]}),
    ("Clients", "clients", {
        "fr": ["consommateurs", "satisfaction", "avis clients", "prix"],
        "en": ["consumers", "customer satisfaction", "reviews", "price"], "ar": ["المستهلك", "أسعار"]}),
    ("Distribution", "concurrents", {
        "fr": ["magasins", "distribution", "vente en ligne", "partenariat"],
        "en": ["stores", "retail", "online sales", "partnership"], "ar": ["متاجر", "توزيع"]}),
    ("Réglementation", "reglementation", {
        "fr": ["réglementation", "loi", "taxe", "TVA", "droits de douane", "norme"],
        "en": ["regulation", "law", "tax", "import duties", "standard"], "ar": ["قانون", "ضريبة", "جمارك"]}),
]


def suggest_domains(market: Terms, competitors: list[str]) -> list[SearchDomain]:
    """Domaines de départ pour un marché quelconque, dans les langues où ses mots sont donnés."""
    market = {lang: words for lang, words in _without_blanks(market).items() if words}
    domains = [SearchDomain(name="Marché", section="marche", terms=market)]
    if competitors:
        domains.append(SearchDomain(name="Concurrents", section="concurrents", context=market,
                                    terms={lang: competitors for lang in market}))
    for name, section, terms in USUAL_DOMAINS:
        domains.append(SearchDomain(name=name, section=section, context=market,
                                    terms={lang: terms[lang] for lang in market}))
    return domains


def domain_sources(domains: list[SearchDomain], geography: Terms, period_days: int, country: str = "MA") -> list[SearchSource]:
    """Une recherche par domaine et par langue renseignée, puis les recherches arXiv demandées."""
    sources = []
    for domain in domains:
        for language in LANGUAGES:
            if not domain.terms.get(language):
                continue
            query = build_query(domain, language, geography, period_days)
            params = urlencode({"q": query, "hl": language, "gl": country, "ceid": f"{country}:{language}"})
            sources.append(SearchSource(name=f"Google News : {domain.name} ({language})", type="rss",
                                        url=f"{GOOGLE_NEWS}?{params}", domain=domain.name,
                                        language=language, query=query))
    papers = [_arxiv_source(d) for d in domains if d.use_arxiv and d.terms.get("en")]
    return sources[:MAX_SEARCHES] + papers


def load_templates() -> dict[str, dict]:
    """Modèles de projet prêts à l'emploi : réglages, domaines et premiers faits."""
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted(TEMPLATES_DIR.glob("*.json"))
            if "." not in path.stem}


def template_analysis(template_id: str) -> dict | None:
    path = TEMPLATES_DIR / f"{template_id}.analyse.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def template_facts_csv(template_id: str) -> str:
    path = TEMPLATES_DIR / f"{template_id}.faits.csv"
    return path.read_text(encoding="utf-8") if path.exists() else ""
