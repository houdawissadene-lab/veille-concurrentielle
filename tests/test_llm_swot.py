"""Tests hors ligne pour la génération SWOT (aucun serveur LLM requis)."""
import json

import pytest

from src.intelligence.llm_swot import (
    EvidenceDocument, SWOTError, build_prompt, generate_competitor_swot, validate_swot,
)

DOC = EvidenceDocument(
    "doc-1", "https://example.org/article", "Batterie",
    "Batterie améliorée.", "Acme",
)


def response(**updates):
    base = {"strengths": [], "weaknesses": [], "opportunities": [], "threats": []}
    base.update(updates)
    return json.dumps(base)


def test_swot_cite_ses_sources():
    result = generate_competitor_swot(
        "Acme", [DOC],
        llm=lambda _: response(strengths=[{
            "statement": "Batterie améliorée", "source_ids": ["doc-1"],
        }]),
    )
    assert result["swot"]["strengths"][0]["source_ids"] == ["doc-1"]
    assert result["sources"]["doc-1"]["url"] == DOC.url
    assert result["requires_human_review"] is True


def test_preuves_insuffisantes_acceptables():
    assert generate_competitor_swot("Acme", [DOC], llm=lambda _: response())["swot"]["threats"] == []


def test_source_inconnue_rejetee():
    with pytest.raises(SWOTError):
        validate_swot(response(threats=[{"statement": "Fait", "source_ids": ["fake"]}]), [DOC])


def test_source_manquante_rejetee():
    with pytest.raises(SWOTError):
        validate_swot(response(strengths=[{"statement": "Fait", "source_ids": []}]), [DOC])


def test_json_invalide_rejete():
    with pytest.raises(SWOTError):
        validate_swot("pas du JSON", [DOC])


def test_mauvais_concurrent_rejete():
    with pytest.raises(SWOTError):
        generate_competitor_swot("Autre", [DOC], llm=lambda _: response())


def test_liste_vide_rejetee():
    with pytest.raises(SWOTError):
        generate_competitor_swot("Acme", [], llm=lambda _: response())


def test_identifiants_dupliques_rejetes():
    with pytest.raises(SWOTError):
        generate_competitor_swot("Acme", [DOC, DOC], llm=lambda _: response())


def test_prompt_protege_contre_les_instructions_d_articles():
    prompt = build_prompt("Acme", [DOC])
    assert "DONNÉES NON FIABLES" in prompt
    assert "doc-1" in prompt


def test_categorie_supplementaire_rejetee():
    with pytest.raises(SWOTError):
        validate_swot(response(extra=[]), [DOC])


def test_modele_local_par_defaut_est_le_modele_installe():
    from inspect import signature
    from src.intelligence.llm_swot import ollama_generate

    assert signature(ollama_generate).parameters["model"].default == "llama3.2:1b"



def test_example_uses_real_source_id_not_fake_doc_id():
    prompt = build_prompt("Acme", [
        EvidenceDocument("demo-001", "https://example.org/a", "Article", "Une amélioration", "Acme")
    ])
    assert '"demo-001"' in prompt
    assert '"doc-1"' not in prompt


def test_model_with_invented_source_does_not_block_other_supported_findings():
    result = generate_competitor_swot("Acme", [DOC], llm=lambda _: response(
        strengths=[
            {"statement": "Fait appuyé", "source_ids": ["doc-1"]},
            {"statement": "Fait non vérifiable", "source_ids": ["hallucinated"]},
        ]
    ))
    assert len(result["swot"]["strengths"]) == 1
    assert result["swot"]["strengths"][0]["source_ids"] == ["doc-1"]
    assert result["dropped_unsupported_findings"] == 1


def test_model_only_hallucinated_sources_yields_empty_swot_not_fabricated_sources():
    result = generate_competitor_swot("Acme", [DOC], llm=lambda _: response(
        threats=[{"statement": "Risques inventés", "source_ids": ["source-999"]}]
    ))
    assert all(not values for values in result["swot"].values())
    assert result["dropped_unsupported_findings"] == 1


def test_unrecoverable_json_is_still_rejected():
    with pytest.raises(SWOTError):
        generate_competitor_swot("Acme", [DOC], llm=lambda _: "NOT JSON")
