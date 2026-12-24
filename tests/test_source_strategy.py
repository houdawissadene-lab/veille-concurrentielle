"""Recherches par domaine et par langue (sans réseau)."""
from urllib.parse import parse_qs, urlparse

import pytest
from pydantic import ValidationError

from src.acquisition import collector
from src.acquisition.gdelt import SourceUnavailable
from src.common.models import Source
from src.intelligence.facts import facts_from_csv
from src.presentation.projects import ProjectBody
from src.sources.strategy import (LANGUAGES, SearchDomain, build_query, domain_sources, load_templates,
                                  template_facts_csv)

RECHARGE = SearchDomain(name="Recharge", terms={"fr": ["bornes de recharge", " "], "ar": ["محطات الشحن"], "en": []},
                        context={"fr": ["voiture"]})
GEOGRAPHY = {"fr": ["Maroc"], "ar": ["المغرب"]}


def test_groupes_relies_par_or_et_croises():
    domain = SearchDomain(name="Batterie", terms={"en": ['LFP "battery"', "solid-state"]}, context={"en": ["EV"]})
    assert build_query(domain, "en", {"en": ["Morocco"]}, 30) == \
        '("LFP battery" OR "solid-state") ("EV") ("Morocco") when:30d'
    domain.use_geography = False
    assert "Morocco" not in build_query(domain, "en", {"en": ["Morocco"]}, 30)


def test_une_recherche_par_langue_renseignee():
    sources = domain_sources([RECHARGE], GEOGRAPHY, 90)
    assert [(s.domain, s.language) for s in sources] == [("Recharge", "fr"), ("Recharge", "ar")]
    params = parse_qs(urlparse(sources[1].url).query)
    assert (params["hl"], params["ceid"]) == (["ar"], ["MA:ar"])
    assert params["q"] == [sources[1].query] == ['("محطات الشحن") ("المغرب") when:90d']


def test_langue_inconnue_refusee():
    with pytest.raises(ValidationError):
        SearchDomain(name="x", terms={"de": ["Elektroauto"]})


@pytest.mark.parametrize("template_id", list(load_templates()))
def test_modeles_valides(template_id):
    template = load_templates()[template_id]
    project = ProjectBody(**template)
    sources = domain_sources(project.domains, project.geography, project.period_days)
    assert {s.domain for s in sources} == {d.name for d in project.domains}
    assert {s.language for s in sources} == set(LANGUAGES)
    assert facts_from_csv(template_facts_csv(template_id))


def google(monkeypatch, statuses):
    """Google News répond avec ces statuts, l'un après l'autre ; renvoie les attentes demandées."""
    waits, answers = [], iter(statuses)
    monkeypatch.setattr(collector.time, "sleep", waits.append)
    monkeypatch.setattr(collector.feedparser, "parse", lambda url: collector.feedparser.FeedParserDict(
        status=next(answers), bozo=False, entries=[{"link": "https://a.ma/1", "title": "Titre"}]))
    return waits


NEWS = Source("Google News : x", "https://news.google.com/rss/search?q=x")


def test_google_news_reessaie_apres_un_refus(monkeypatch):
    waits = google(monkeypatch, [503, 200])
    assert len(collector.collect(NEWS)) == 1
    assert waits[1] == collector.GOOGLE_WAITS[0]


def test_google_news_coupure_n_est_pas_une_recherche_vide(monkeypatch):
    monkeypatch.setattr(collector.time, "sleep", lambda s: None)
    monkeypatch.setattr(collector.feedparser, "parse",
                        lambda url: collector.feedparser.FeedParserDict(bozo=True, entries=[]))
    with pytest.raises(SourceUnavailable):
        collector.collect(NEWS)


def test_google_news_en_panne_est_signale(monkeypatch):
    google(monkeypatch, [503, 429, 503])
    with pytest.raises(SourceUnavailable):
        collector.collect(NEWS)
