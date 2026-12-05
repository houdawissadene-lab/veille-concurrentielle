from src.sources.registry import load_sources


def test_load_sources():
    assert load_sources()[0].type == "rss"
