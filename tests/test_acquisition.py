from datetime import datetime, timezone

import pytest
from unittest.mock import patch, Mock
from urllib.error import HTTPError
from src.acquisition.collector import collect
from src.acquisition.crawler import _robots_lines as robots_lines, extract_urls, is_allowed_by_robots
from src.acquisition.scraper import scrape
from src.acquisition.api_connector import fetch_from_api
from src.acquisition.resources import resource_to_raw_document
from src.common.models import Source

@pytest.fixture(autouse=True)
def robots_txt_vide():
    """Aucun accès réseau pour lire les robots.txt pendant les tests."""
    with patch('src.acquisition.crawler._robots_lines', return_value=[]) as lines:
        yield lines


def test_robots_interdit(robots_txt_vide):
    robots_txt_vide.return_value = ["User-agent: *", "Disallow: /rss"]
    assert not is_allowed_by_robots("https://a.com/rss/1")
    assert is_allowed_by_robots("https://a.com/autre")


@pytest.mark.parametrize("code, allowed", [(403, False), (404, True)])
def test_robots_refuse_ou_absent(robots_txt_vide, code, allowed):
    robots_txt_vide.side_effect = robots_lines
    error = HTTPError("https://a.com/robots.txt", code, "", {}, None)
    with patch('src.acquisition.crawler.urlopen', side_effect=error):
        assert is_allowed_by_robots("https://a.com/flux") is allowed


def test_collect_local_feed():
    assert len(collect(Source("s", "data/samples/feed.xml"))) == 2

def test_collect_unsupported_type():
    source = Source(name="test", url="http://test.com", type="api")
    assert collect(source) == []

def test_collect_invalid_url():
    source = Source(name="test", url="http://url-invalide-qui-nexiste-pas.com/rss", type="rss")
    result = collect(source)
    assert isinstance(result, list)

@patch('src.acquisition.crawler.time.sleep')
@patch('src.acquisition.crawler.RobotFileParser')
@patch('src.acquisition.crawler.requests.get')
def test_extract_urls_success(mock_get, mock_rp_class, mock_sleep):
    mock_rp = Mock()
    mock_rp.can_fetch.return_value = True
    mock_rp_class.return_value = mock_rp

    mock_response = Mock()
    mock_response.text = '<html><body><a href="/page1">Link 1</a><a href="https://other.com">External</a></body></html>'
    mock_response.raise_for_status = Mock()
    mock_get.return_value = mock_response
    
    urls = extract_urls("https://example.com", max_urls=10)
    
    assert "https://example.com/page1" in urls
    assert "https://other.com" not in urls
    mock_sleep.assert_called_once()

@patch('src.acquisition.crawler.time.sleep')
@patch('src.acquisition.crawler.RobotFileParser')
@patch('src.acquisition.crawler.requests.get')
def test_extract_urls_network_error(mock_get, mock_rp_class, mock_sleep):
    mock_rp = Mock()
    mock_rp.can_fetch.return_value = True
    mock_rp_class.return_value = mock_rp

    mock_get.side_effect = Exception("Network Error")
    urls = extract_urls("https://example.com")
    assert urls == []

@patch('src.acquisition.scraper.requests.get')
def test_scrape_success(mock_get):
    mock_response = Mock()
    mock_response.text = '<html><head><title>Test Page</title></head><body><p>Hello world</p></body></html>'
    mock_response.raise_for_status = Mock()
    mock_get.return_value = mock_response
    
    doc = scrape("https://example.com/page1", source_name="test_source")
    
    assert doc is not None
    assert doc.title == "Test Page"
    assert "Hello world" in doc.content
    assert doc.url == "https://example.com/page1"

@patch('src.acquisition.scraper.requests.get')
def test_scrape_network_error(mock_get):
    mock_get.side_effect = Exception("Network Error")
    doc = scrape("https://example.com/page1")
    assert doc is None

@patch('src.acquisition.api_connector.requests.get')
def test_fetch_from_api_success(mock_get):
    mock_response = Mock()
    mock_response.json.return_value = {
        'articles': [
            {'title': 'Titre 1', 'description': 'Contenu 1', 'url': 'http://test.com/1', 'publishedAt': '2023-01-01'},
            {'title': 'Titre 2', 'description': 'Contenu 2', 'url': 'http://test.com/2', 'publishedAt': '2023-01-02'}
        ]
    }
    mock_response.raise_for_status = Mock()
    mock_get.return_value = mock_response

    docs = fetch_from_api("https://api.example.com/news", source_name="test_api")

    assert len(docs) == 2
    assert docs[0].title == 'Titre 1'
    assert docs[0].source == 'test_api'

@patch('src.acquisition.api_connector.requests.get')
def test_fetch_from_api_network_error(mock_get):
    mock_get.side_effect = Exception("Network Error")
    docs = fetch_from_api("https://api.example.com/news")
    assert docs == []

@patch('src.acquisition.resources.requests.get')
def test_resource_csv(mock_get):
    mock_response = Mock()
    mock_response.text = "name,age\nAlice,30\nBob,25"
    mock_response.raise_for_status = Mock()
    mock_get.return_value = mock_response
    
    doc = resource_to_raw_document("https://example.com/data.csv", 'csv', 'test')
    assert doc is not None
    assert "Alice" in doc.content

@patch('src.acquisition.resources.requests.get')
def test_resource_image(mock_get):
    doc = resource_to_raw_document("https://example.com/logo.png", 'image', 'test')
    assert doc is not None
    assert "[Image]" in doc.content

@patch('src.acquisition.crawler.time.sleep')
@patch('src.acquisition.crawler.RobotFileParser')
@patch('src.acquisition.crawler.requests.get')
def test_extract_urls_blocked_by_robots(mock_get, mock_rp_class, mock_sleep):
    mock_rp = Mock()
    mock_rp.can_fetch.return_value = False
    mock_rp_class.return_value = mock_rp
    
    urls = extract_urls("https://example.com/secret")
    assert urls == []
    mock_get.assert_not_called()

@patch('src.acquisition.collector.is_allowed_by_robots', return_value=True)
@patch('src.acquisition.scraper.requests.get')
def test_collect_html_avec_date(mock_get, mock_robots):
    mock_get.return_value = Mock(text='<html><head><title>T</title><meta property="article:published_time" '
                                      'content="2026-12-14T08:00:00+01:00"></head><body>Texte</body></html>')
    docs = collect(Source("site", "https://example.com/a", "html"))
    assert [(d.title, d.published) for d in docs] == [("T", "2026-12-14T08:00:00+01:00")]


@patch('src.acquisition.collector.scrape')
@patch('src.acquisition.collector.is_allowed_by_robots', return_value=False)
def test_collect_html_respecte_robots(mock_robots, mock_scrape):
    assert collect(Source("site", "https://example.com/a", "html")) == []
    mock_scrape.assert_not_called()


@patch('src.acquisition.social.requests.get')
def test_collect_mastodon(mock_get):
    recent = datetime.now(timezone.utc).isoformat()
    mock_get.return_value = Mock(json=lambda: [
        {"url": "https://m.example/1", "content": "<p>Nouvelle <b>Samba</b></p>", "created_at": recent},
        {"url": "https://m.example/2", "content": "", "created_at": recent},
        {"url": "https://m.example/3", "content": "Trop ancien", "created_at": "2011-10-14T08:00:00.000Z"}])
    docs = collect(Source("Mastodon", "https://m.example/api", "mastodon"))
    assert [(d.url, d.content) for d in docs] == [("https://m.example/1", "Nouvelle Samba")]


@patch('src.acquisition.social.requests.get', side_effect=Exception("Network Error"))
def test_collect_mastodon_network_error(mock_get):
    assert collect(Source("Mastodon", "https://m.example/api", "mastodon")) == []


@patch('src.acquisition.collector.feedparser.parse')
@patch('src.acquisition.collector.is_allowed_by_robots', return_value=False)
def test_collect_flux_respecte_robots_sauf_exception(mock_robots, mock_parse):
    mock_parse.return_value = Mock(bozo=False, **{"get.return_value": 200}, entries=[{"link": "https://a.com/1", "title": "T"}])
    assert collect(Source("m", "https://media.example/rss", "media")) == []
    mock_parse.assert_not_called()
    assert len(collect(Source("g", "https://news.google.com/rss/search?q=x", "rss"))) == 1
