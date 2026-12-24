"""Tests de la comparaison des concurrents sur les données du pipeline."""
import json

from src.intelligence.competitors import (
    compare_competitors, competitor_profiles, llm_swot_from_bundles, rule_based_swot,
)


def bundle(record_id, competitor, topic, price=None, currency=None, content=""):
    return {
        "record_id": record_id, "competitor": competitor, "source_url": f"https://example.org/{record_id}",
        "topics": [topic], "price": price, "currency": currency,
        "published_at": "2026-12-11T08:00:00+00:00",
        "document_record": {
            "title": "Annonce innovation", "clean_text": content,
            "keywords_found": ["IA"], "source_url": f"https://example.org/{record_id}",
        },
    }


def test_profils_vides():
    assert competitor_profiles([]) == []
    assert compare_competitors([])["competitor_count"] == 0


def test_regroupement_par_concurrent():
    docs = [
        bundle("a1", "Acme", "Innovation", price=100, currency="EUR"),
        bundle("a2", "Acme", "Innovation", price=120, currency="EUR"),
        bundle("b1", "Beta", "Marché"),
        bundle("c1", None, "Marché"),
    ]
    report = compare_competitors(docs)
    assert report["competitor_count"] == 2
    assert report["total_documents_with_competitor"] == 3
    acme = next(p for p in report["competitors"] if p["competitor"] == "Acme")
    assert acme["document_count"] == 2
    assert acme["topics"] == {"Innovation": 2}
    assert acme["price_stats_by_currency"]["EUR"]["average"] == 110.0


def test_pas_de_melange_de_devises():
    docs = [
        bundle("a1", "Acme", "Innovation", 100, "EUR"),
        bundle("a2", "Acme", "Innovation", 110, "USD"),
    ]
    prices = competitor_profiles(docs)[0]["price_stats_by_currency"]
    assert set(prices) == {"EUR", "USD"}


def test_swot_par_regles_cite_documents():
    docs = [
        bundle("a1", "Acme", "Innovation", content="Une innovation produit."),
        bundle("b1", "Beta", "Innovation", content="Innovation."),
    ]
    result = rule_based_swot("Acme", docs)
    assert result["swot"]["strengths"][0]["source_ids"] == ["a1"]
    assert "b1" not in result["sources"]
    assert result["requires_human_review"]


def test_swot_sans_preuves_reste_vide():
    record = bundle("a1", "Acme", "Général", content="Bonjour.")
    record["document_record"]["title"] = "Message neutre"
    result = rule_based_swot("Acme", [record])
    assert all(not v for v in result["swot"].values())


def test_llm_adapte_documents_et_citations():
    docs = [bundle("a1", "Acme", "Innovation", content="Innovation de batterie.")]
    def fake_llm(prompt):
        assert "Innovation de batterie." in prompt
        return json.dumps({
            "strengths": [{"statement": "Innovation signalée", "source_ids": ["a1"]}],
            "weaknesses": [], "opportunities": [], "threats": [],
        })
    result = llm_swot_from_bundles("Acme", docs, llm=fake_llm)
    assert result["sources"]["a1"]["url"] == "https://example.org/a1"


def test_bundles_non_mutes():
    doc = bundle("a1", "Acme", "Innovation", content="Qualité du produit")
    before = json.dumps(doc, sort_keys=True)
    competitor_profiles([doc])
    rule_based_swot("Acme", [doc])
    assert json.dumps(doc, sort_keys=True) == before


def test_document_compte_pour_chaque_concurrent_mais_prix_au_principal():
    doc = bundle("x1", "Acme", "prix", 100, "EUR", "Croissance face à Beta")
    doc["document_record"]["competitors"] = ["Acme", "Beta"]
    report = compare_competitors([doc])
    assert {p["competitor"]: p["document_count"] for p in report["competitors"]} == {"Acme": 1, "Beta": 1}
    assert report["total_documents_with_competitor"] == 1
    prices = {p["competitor"]: p["price_stats_by_currency"] for p in report["competitors"]}
    assert prices["Acme"]["EUR"]["count"] == 1 and prices["Beta"] == {}
    assert rule_based_swot("Beta", [doc])["swot"]["opportunities"]


def test_llm_limits_documents_for_small_local_model():
    docs = [bundle(f"a{i}", "Acme", "Innovation", content=f"Fait {i}.") for i in range(10)]
    seen = {}
    def fake_llm(prompt):
        seen["prompt"] = prompt
        return json.dumps({"strengths": [], "weaknesses": [],
                           "opportunities": [], "threats": []})
    result = llm_swot_from_bundles("Acme", docs, llm=fake_llm)
    assert len(result["sources"]) == 6
    assert set(result["sources"]) == {"a0", "a1", "a2", "a7", "a8", "a9"}
