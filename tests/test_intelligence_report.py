"""Tests de l'interface Intelligence qui consomme les bundles du pipeline."""
from src.intelligence.report import analyze_processed_bundles


def test_analyse_vide():
    result = analyze_processed_bundles([])
    assert result["weekly_keyword_counts"] == {}
    assert result["weekly_keyword_changes"] == {}
    assert result["competitors"]["competitor_count"] == 0
    assert result["swot_by_competitor"] == {}


def test_analyse_de_bundles_reels_au_format_pipeline():
    bundles = [
        {
            "record_id": "a1", "competitor": "Acme",
            "source_url": "https://example.org/a1",
            "source_name": "Flux", "published_at": "2026-12-07T08:00:00Z",
            "topics": ["Innovation"], "price": 100, "currency": "EUR",
            "document_record": {
                "title": "Innovation", "clean_text": "Innovation de batterie",
                "keywords_found": ["IA"],
            },
        },
        {
            "record_id": "a2", "competitor": "Acme",
            "source_url": "https://example.org/a2",
            "source_name": "Flux", "published_at": "2026-12-21T08:00:00Z",
            "topics": ["Innovation"], "price": 110, "currency": "EUR",
            "document_record": {
                "title": "Qualité", "clean_text": "Qualité du produit",
                "keywords_found": ["IA"],
            },
        },
    ]
    result = analyze_processed_bundles(bundles)
    assert result["weekly_keyword_counts"] == {"2026-W50": {"IA": 1}, "2026-W52": {"IA": 1}}
    assert result["weekly_keyword_changes"]["2026-W51"]["IA"]["count"] == 0
    assert result["competitors"]["competitor_count"] == 1
    assert result["competitors"]["competitors"][0]["price_stats_by_currency"]["EUR"]["average"] == 105
    assert result["swot_by_competitor"]["Acme"]["requires_human_review"] is True
