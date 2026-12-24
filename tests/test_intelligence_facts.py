"""Faits sourcés : validation et import CSV."""
import pytest
from pydantic import ValidationError

from src.intelligence.facts import FactBody, ImportRefused, facts_from_csv, facts_to_csv, merge_facts

FACT = {"category": "modele", "subject": "Dacia Spring", "metric": "Prix", "value": "215 000", "unit": "MAD",
        "source_name": "Dacia", "source_url": "https://www.dacia.ma/", "collected_on": "2026-12-24",
        "confidence": "elevee"}


@pytest.mark.parametrize("value, stored", [("215 000", "215000"), ("26,8", "26.8"), ("215\u202f000", "215000")])
def test_nombre_normalise_quand_il_y_a_une_unite(value, stored):
    assert FactBody(**{**FACT, "value": value}).value == stored


@pytest.mark.parametrize("change", [
    {"value": "environ 215000"}, {"source_url": "javascript:alert(1)"}, {"source_name": " "},
    {"confidence": "certaine"}, {"collected_on": ""}, {"category": "autre"}])
def test_fait_sans_preuve_ou_mal_forme_refuse(change):
    with pytest.raises(ValidationError):
        FactBody(**{**FACT, **change})


def test_texte_libre_sans_unite():
    assert FactBody(**{**FACT, "unit": "", "value": "Exonération"}).value == "Exonération"


def test_export_puis_import_identique():
    facts, added, _ = merge_facts([], [FactBody(**FACT, verified=True, note="a, b ; « c »")])
    text = facts_to_csv(facts)
    assert added == 1
    assert merge_facts(facts, facts_from_csv("\ufeff" + text))[0] == facts


def test_csv_d_excel_avec_points_virgules():
    header, row = ";".join(FACT), ";".join(FACT.values())
    assert facts_from_csv(f"{header}\r\n{row}\r\n;;;\r\n")[0].value == "215000"


def test_une_ligne_refusee_bloque_tout_et_donne_sa_place():
    good = ",".join(FACT.values())
    with pytest.raises(ImportRefused, match="ligne 3 : .*confidence.*elevee"):
        facts_from_csv("\n".join([",".join(FACT), good, good.replace("elevee", "sûr")]))
    with pytest.raises(ImportRefused, match="source_url"):
        facts_from_csv("category,subject\nmarche,Maroc")


def test_meme_mesure_et_meme_source_remplacees():
    facts, _, _ = merge_facts([], [FactBody(**FACT)])
    merged, added, updated = merge_facts(facts, [FactBody(**{**FACT, "value": "199000"}),
                                                 FactBody(**{**FACT, "source_url": "https://autre.ma/"})])
    assert (added, updated) == (1, 1)
    assert [f["value"] for f in merged] == ["199000", "215000"]
    assert merged[0]["id"] == facts[0]["id"]
