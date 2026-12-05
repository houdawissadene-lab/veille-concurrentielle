from src.common.models import CleanDocument
from src.intelligence.analyzer import keyword_trends


def test_keyword_trends():
    doc = CleanDocument("s", "u", "t", "c", keywords=["AI"])
    assert keyword_trends([doc, doc]) == {"AI": 2}
