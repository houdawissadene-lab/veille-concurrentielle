import pytest
from unittest.mock import patch, Mock
from src.acquisition.collector import collect
from src.acquisition.crawler import extract_urls
from src.common.models import Source

def test_collect_local_feed():
    assert len(collect(Source("s", "data/samples/feed.xml"))) == 2

def test_collect_unsupported_type():
    source = Source(name="test", url="http://test.com", type="api")
    assert collect(source) == []

def test_collect_invalid_url():
    source = Source(name="test", url="http://url-invalide-qui-nexiste-pas.com/rss", type="rss")
    result = collect(source)
    assert isinstance(result, list)

@patch('src.acquisition.crawler.requests.get')
def test_extract_urls_success(mock_get):
    mock_response = Mock()
    mock_response.text = '<html><body><a href="/page1">Link 1</a><a href="https://other.com">External</a></body></html>'
    mock_response.raise_for_status = Mock()
    mock_get.return_value = mock_response
    
    urls = extract_urls("https://example.com", max_urls=10)
    
    assert "https://example.com/page1" in urls
    assert "https://other.com" not in urls

@patch('src.acquisition.crawler.requests.get')
def test_extract_urls_network_error(mock_get):
    mock_get.side_effect = Exception("Network Error")
    urls = extract_urls("https://example.com")
    assert urls == []