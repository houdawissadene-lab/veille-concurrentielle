import pytest
from src.common.models import Source
from src.acquisition.collector import collect

def test_collect_unsupported_type():
    source = Source(name="test", url="http://test.com", type="api")
    assert collect(source) == []

def test_collect_invalid_url():
    source = Source(name="test", url="http://url-invalide-qui-nexiste-pas.com/rss", type="rss")
    result = collect(source)
    assert isinstance(result, list)