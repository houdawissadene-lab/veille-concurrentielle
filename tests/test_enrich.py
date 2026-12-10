from src.processing.enrich import normalize_url, doc_id, parse_date, classify_topics


def test_normalize_url_enleve_utm():
    url = "https://Exemple.com/a/?utm_source=x&id=3"
    assert normalize_url(url) == "https://exemple.com/a?id=3"


def test_doc_id_identique_pour_meme_url():
    assert doc_id("https://exemple.com/a?utm_x=1") == doc_id("https://exemple.com/a")


def test_parse_date():
    assert parse_date("2026-12-08").startswith("2026-12-08")
    assert parse_date("pas une date") is None


def test_classify_topics():
    topics = {"pricing": ["prix"], "innovation": ["lancement"]}
    assert classify_topics("Nouveau PRIX annoncé", topics) == ["pricing"]