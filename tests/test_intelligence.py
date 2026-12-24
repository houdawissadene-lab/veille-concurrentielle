from src.common.models import CleanDocument
from src.intelligence.analyzer import keyword_trends, keyword_trends_by_week, week_of


def make_doc(published, keywords):
    return CleanDocument("s", "u", "t", "c", published, keywords)


def test_keyword_trends():
    doc = CleanDocument("s", "u", "t", "c", keywords=["AI"])
    assert keyword_trends([doc, doc]) == {"AI": 2}


def test_week_of():
    assert week_of("2026-12-15T10:00:00+00:00") == "2026-W51"


def test_week_of_bad_dates():
    assert week_of("") is None
    assert week_of("pas une date") is None


def test_keyword_trends_by_week():
    docs = [
        make_doc("2026-12-07T09:00:00+00:00", ["AI"]),
        make_doc("2026-12-14T10:00:00+00:00", ["AI"]),
        make_doc("2026-12-15T09:00:00+00:00", ["AI", "cloud"]),
    ]
    assert keyword_trends_by_week(docs) == {
        "2026-W50": {"AI": 1},
        "2026-W51": {"AI": 2, "cloud": 1},
    }


def test_keyword_trends_by_week_skips_missing_date():
    docs = [make_doc("", ["AI"]), make_doc("2026-12-15T09:00:00+00:00", ["AI"])]
    assert keyword_trends_by_week(docs) == {"2026-W51": {"AI": 1}}


def test_keyword_trends_by_week_empty():
    assert keyword_trends_by_week([]) == {}