from unittest.mock import Mock
from urllib.parse import parse_qs, urlparse

import pytest
import requests

from src.acquisition import arxiv
from src.acquisition.collector import collect
from src.acquisition.gdelt import SourceUnavailable
from src.sources.strategy import SearchDomain, domain_sources

FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2612.07898v1</id>
    <published>2026-12-07T18:00:00Z</published>
    <title>Fast charging of
  LFP batteries</title>
    <summary>  We study LFP cells.
</summary>
    <link href="http://arxiv.org/abs/2612.07898v1" rel="alternate" type="text/html"/>
    <link title="pdf" href="http://arxiv.org/pdf/2612.07898v1" rel="related" type="application/pdf"/>
  </entry>
</feed>"""
ERROR = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
<id>http://arxiv.org/api/errors#incorrect_id_format</id><title>Error</title><summary>incorrect id format</summary>
<link href="http://arxiv.org/api/errors#incorrect_id_format" rel="alternate" type="text/html"/></entry></feed>"""

DOMAIN = SearchDomain(name="Technologie", terms={"en": ["LFP battery", "solid-state battery"], "fr": ["batterie"]},
                      context={"en": ["electric vehicle"]}, use_arxiv=True)


@pytest.fixture(autouse=True)
def no_pause(monkeypatch):
    monkeypatch.setattr(arxiv, "PAUSE", 0)


def _answer(monkeypatch, content=FEED, status=200):
    get = Mock(return_value=Mock(status_code=status, content=content))
    monkeypatch.setattr(arxiv.requests, "get", get)
    return get


def _source():
    return next(s for s in domain_sources([DOMAIN], {"en": ["Morocco"]}, 90) if s.type == "arxiv")


def test_query_uses_english_words_and_is_only_added_on_demand():
    source = _source()
    assert source.query == '(abs:"LFP battery" OR abs:"solid-state battery") AND (abs:"electric vehicle")'
    assert parse_qs(urlparse(source.url).query)["search_query"] == [source.query]
    off = DOMAIN.model_copy(update={"use_arxiv": False})
    assert all(s.type == "rss" for s in domain_sources([off], {}, 90))


def test_collect_reads_papers(monkeypatch):
    _answer(monkeypatch)
    [paper] = collect(_source())
    assert (paper.title, paper.content) == ("Fast charging of LFP batteries", "We study LFP cells.")
    assert paper.url == "http://arxiv.org/abs/2612.07898v1" and paper.published == "2026-12-07T18:00:00Z"


@pytest.mark.parametrize("content, status", [(FEED, 503), (ERROR, 200), (b"<html>panne", 200)])
def test_failure_is_reported_not_taken_for_an_empty_search(monkeypatch, content, status):
    _answer(monkeypatch, content, status)
    with pytest.raises(SourceUnavailable):
        collect(_source())


def test_network_failure_is_reported(monkeypatch):
    monkeypatch.setattr(arxiv.requests, "get", Mock(side_effect=requests.ConnectionError()))
    with pytest.raises(SourceUnavailable):
        collect(_source())
