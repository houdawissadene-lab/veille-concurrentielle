from src.processing.classifier import classify_record
from src.processing.deduplicator import Deduplicator, compute_content_hash
from src.processing.enricher import PRICE_PATTERN


def test_same_content_same_hash():
    assert compute_content_hash("Title", "<p>Hello</p>") == compute_content_hash("title", "hello")


def test_url_fragment_is_duplicate():
    dedup = Deduplicator()
    assert not dedup.is_duplicate("h1", "https://a.com/x")
    assert dedup.is_duplicate("h2", "https://a.com/x#copy")


def test_classification():
    assert classify_record("New cloud pricing", ["pricing"], ["cloud"]).primary_topic == "pricing"
    assert classify_record("hello", ["pricing"], []).primary_topic == "Uncategorized"


def test_price_extraction():
    assert PRICE_PATTERN.findall("cost 1,200 \u20ac") == ["1,200 \u20ac"]
    assert PRICE_PATTERN.findall("only 29 USD") == ["29 USD"]
