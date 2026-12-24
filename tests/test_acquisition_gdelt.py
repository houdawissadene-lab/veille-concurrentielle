"""Recherche GDELT, sans réseau ni attente."""
from types import SimpleNamespace

import pytest
import requests

from src import pipeline
from src.acquisition import gdelt
from src.common.models import RawDocument, Source
from src.presentation.services import _without_repeats
from src.storage.database import Storage

ARTICLES = ('{"articles": [{"url": "https://a.com/1", "title": "Nike , Adidas : new shoes", "domain": "a.com",'
            ' "seendate": "20261222T011500Z"}, {"url": "", "title": "sans adresse"}]}')


@pytest.fixture
def answers(monkeypatch):
    """Réponses successives de GDELT : un texte, un statut ou une erreur réseau."""
    queue = []

    def fake_get(url, headers, timeout):
        answer = queue.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(status_code=answer if isinstance(answer, int) else 200, text=str(answer))

    monkeypatch.setattr(gdelt, "PAUSE", 0)
    monkeypatch.setattr(gdelt.requests, "get", fake_get)
    return queue


def test_articles_apres_un_nouvel_essai(answers):
    answers += [requests.ConnectionError(), ARTICLES]
    docs = gdelt.fetch_gdelt("https://gdelt", "GDELT : concurrents")
    assert [(d.title, d.url, d.published) for d in docs] == [
        ("Nike, Adidas : new shoes - a.com", "https://a.com/1", "2026-12-22T01:15:00+00:00")]


@pytest.mark.parametrize("replies, message", [
    ([requests.ConnectionError(), requests.Timeout()], "ne répond pas"),
    ([429, 429], "limite le nombre de recherches"),
    ([500, 500], "erreur 500"),
    (["Your search contained a keyword that was too short."], "refusé cette recherche"),
])
def test_panne_expliquee(answers, replies, message):
    answers += replies
    with pytest.raises(gdelt.SourceUnavailable, match=message):
        gdelt.fetch_gdelt("https://gdelt", "GDELT")


@pytest.mark.parametrize("found, google", [(None, True), (3, True), (pipeline.GDELT_MIN_ARTICLES, False)])
def test_google_news_prend_le_relais(tmp_path, monkeypatch, found, google):
    calls = []

    def fake_collect(source):
        calls.append(source.name)
        if source.type == "gdelt" and found is None:
            raise gdelt.SourceUnavailable("GDELT ne répond pas")
        return [RawDocument(source.name, f"https://{len(calls)}/{i}", f"Nike {len(calls)} {i}", "")
                for i in range(found or 1)]

    monkeypatch.setattr(pipeline, "Storage", lambda dry_run=False: Storage(path=tmp_path / "v.json"))
    monkeypatch.setattr("src.acquisition.collector.collect", fake_collect)
    summary = pipeline.run([], competitors=["Nike"], sources=[
        Source("GDELT : concurrents", "https://gdelt/1", "gdelt"), Source("GDELT : mots-clés", "https://gdelt/2", "gdelt")])
    assert any(s["name"].startswith("Google News") for s in summary) == google
    # Après une panne, la seconde recherche n'est pas tentée mais reste signalée.
    assert ("GDELT : mots-clés" in calls) == (found is not None)
    assert [s["error"] for s in summary[:2]] == ["" if found else "GDELT ne répond pas"] * 2


def test_article_trouve_par_les_deux_recherches():
    def bundle(source, title):
        return {"document_record": {"source_name": source, "title": title}}

    google = bundle("Google News : Nike", "Nike, l'année - Le Monde")
    other = bundle("GDELT : concurrents", "Adidas - lemonde.fr")
    assert _without_repeats([google, bundle("GDELT : concurrents", "Nike , l'année - lemonde.fr"), other]) == [google, other]
