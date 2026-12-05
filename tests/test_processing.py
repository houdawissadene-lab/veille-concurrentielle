from src.common.models import RawDocument
from src.processing.cleaner import process


def test_clean_deduplicate_and_keywords():
    doc = RawDocument("s", "u", "<b>AI</b> news", "said &amp; done")
    result = process([doc, doc], ["AI", "ai news", "sai"])
    assert len(result) == 1
    assert result[0].keywords == ["AI", "ai news"]
