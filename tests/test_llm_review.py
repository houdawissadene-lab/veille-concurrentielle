"""Le modèle peut inventer des catégories ; ne pas leur donner une validation implicite."""
from src.intelligence.llm_review import review_llm_categories


def test_rejects_wrong_swot_category():
    swot = {
        "strengths": [],
        "weaknesses": [{"statement": "faiblesse inventée", "source_ids": ["good"]}],
        "opportunities": [],
        "threats": [{"statement": "attaque inventée", "source_ids": ["price"]}],
    }
    result, rejected = review_llm_categories(swot, {
        "good": "Une innovation produit améliore la qualité",
        "price": "Risque de hausse des prix",
    })
    assert not result["weaknesses"]
    assert len(result["threats"]) == 1
    assert rejected == 1


def test_deduplicates_source_within_category():
    swot = {
        "strengths": [
            {"statement": "premier", "source_ids": ["a"]},
            {"statement": "second", "source_ids": ["a"]},
        ],
        "weaknesses": [], "opportunities": [], "threats": [],
    }
    result, rejected = review_llm_categories(swot, {"a": "Innovation qualité"})
    assert len(result["strengths"]) == 1
    assert rejected == 0


def test_no_sources_not_claimed():
    swot = {"strengths": [{"statement": "assertion", "source_ids": ["fake"]}]}
    result, rejected = review_llm_categories(swot, {})
    assert result["strengths"] == []
    assert rejected == 1
