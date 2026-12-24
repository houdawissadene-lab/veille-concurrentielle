import json
import re

import pytest
from fastapi.testclient import TestClient

from src import pipeline
from src.common.models import RawDocument
from src.intelligence.opportunities import Analysis, ranking, scenario_volumes
from src.presentation import api, services
from src.storage.database import Storage

TEMPLATE = "vehicules-electriques-maroc"


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "veille.json"
    monkeypatch.setattr(services, "Storage", lambda: Storage(path=path))
    monkeypatch.setattr(pipeline, "Storage", lambda dry_run=False: Storage(path=path))
    return TestClient(api.app)


@pytest.fixture
def ev(client):
    return {"project_id": client.post(f"/api/templates/{TEMPLATE}").json()["id"]}


def _texts(report):
    """Tous les textes du rapport, cellules comprises."""
    for block in (b for s in report["sections"] for b in s["blocks"]):
        yield from (block[k] for k in ("text", "title") if k in block)
        if block["type"] == "list":
            yield from block["items"]
        if block["type"] == "table":
            yield from (c if isinstance(c, str) else c["text"] for row in block["rows"] for c in row)


def test_ranking_is_the_weighted_mean():
    analysis = {"criteria": [{"id": "a", "weight": 75}, {"id": "b", "weight": 25}],
                "segments": [{"name": "X", "scores": {"a": 1, "b": 5}}, {"name": "Y", "scores": {"a": 4, "b": 2}}]}
    assert [(s["name"], s["total"]) for s in ranking(analysis)] == [("Y", 3.5), ("X", 2.0)]


def test_scenarios_start_from_a_full_year():
    facts = [{"subject": "Maroc", "metric": "Ventes", "value": "1100", "unit": "véhicules"}]
    analysis = {"scenario_base": {"fact": "Maroc|Ventes", "months": 11, "target": "2027", "label": "ventes"},
                "scenarios": [{"name": "Central", "growth": 50}]}
    result = scenario_volumes(analysis, facts)
    assert result["yearly"] == 1200 and result["scenarios"][0]["volume"] == 1800
    assert scenario_volumes(analysis, []) is None  # fait de départ supprimé


def test_template_analysis_only_cites_existing_facts(client, ev):
    analysis = client.get("/api/analysis", params=ev).json()["analysis"]
    known = {f"{f['subject']}|{f['metric']}" for f in client.get("/api/facts", params=ev).json()["facts"]}
    cited = {r for key in ("segments", "recommendations", "risks") for item in analysis[key] for r in item["facts"]}
    assert cited and cited <= known


def test_put_analysis_recomputes_and_persists(client, ev):
    analysis = client.get("/api/analysis", params=ev).json()["analysis"]
    last = client.get("/api/analysis", params=ev).json()["ranking"][-1]["name"]
    for segment in analysis["segments"]:
        segment["scores"] = {c: 5 if segment["name"] == last else 1 for c in segment["scores"]}
    assert client.put("/api/analysis", params=ev, json=analysis).json()["ranking"][0] == {"name": last, "total": 5.0}
    assert client.get("/api/analysis", params=ev).json()["ranking"][0]["name"] == last


@pytest.mark.parametrize("score", [None, 0, 6])
def test_put_analysis_rejects_missing_or_out_of_range_score(client, ev, score):
    analysis = client.get("/api/analysis", params=ev).json()["analysis"]
    scores = analysis["segments"][0]["scores"]
    scores.pop("prix") if score is None else scores.update(prix=score)
    response = client.put("/api/analysis", params=ev, json=analysis)
    assert response.status_code == 422 and "note de 1 à 5" in response.json()["detail"]


def test_report_has_ten_parts_and_every_citation_is_in_the_register(client, ev):
    report = client.get("/api/report", params=ev).json()
    assert [s["number"] for s in report["sections"]] == list(range(1, 11))
    register = next(b for b in report["sections"][-1]["blocks"] if b["type"] == "table" and b["headers"][0] == "N°")
    numbers = {row[0] for row in register["rows"]}
    cited = {n for text in _texts(report) for n in re.findall(r"\[(\d+)\]", text)}
    assert cited == numbers
    assert all(row[1]["url"].startswith("http") for row in register["rows"])


def test_report_says_so_when_a_cited_fact_was_deleted(client, ev):
    analysis = client.get("/api/analysis", params=ev).json()["analysis"]
    subject, metric = analysis["segments"][0]["facts"][0].split("|")
    fact = next(f for f in client.get("/api/facts", params=ev).json()["facts"]
                if (f["subject"], f["metric"]) == (subject, metric))
    client.delete(f"/api/facts/{fact['id']}", params=ev)
    assert "source(s) manquante(s)" in json.dumps(client.get("/api/report", params=ev).json(), ensure_ascii=False)


def test_report_of_an_empty_project(client):
    pid = {"project_id": client.get("/api/projects").json()[0]["id"]}
    report = client.get("/api/report", params=pid).json()
    assert len(report["sections"]) == 10
    assert any(b["type"] == "missing" for s in report["sections"] for b in s["blocks"])
    assert client.get("/api/export/report", params=pid).content.startswith(b"%PDF")


def test_report_pdf_with_facts(client, ev):
    response = client.get("/api/export/report", params=ev)
    assert response.status_code == 200 and response.content.startswith(b"%PDF")


def test_empty_analysis_is_valid():
    assert ranking(Analysis().model_dump()) == []


def test_collected_papers_get_their_own_part_of_the_report(client, ev, monkeypatch):
    """Collecte complète avec le modèle : seul l'accès au réseau est remplacé."""
    def collect(source):
        if source.type != "arxiv":
            return []
        return [RawDocument(source=source.name, url="http://arxiv.org/abs/2612.07898v1",
                            title="Fast charging of LFP batteries", content="We study LFP cells.",
                            published="2026-12-07T18:00:00Z")]
    monkeypatch.setattr("src.acquisition.collector.collect", collect)
    project = next(p for p in client.get("/api/projects").json() if p["id"] == ev["project_id"])
    assert client.post("/api/collect", json={**project, **ev}).status_code == 200
    blocks = client.get("/api/report", params=ev).json()["sections"][4]["blocks"]
    index = next(i for i, b in enumerate(blocks) if b.get("text", "").startswith("Publications scientifiques"))
    assert blocks[index + 2]["items"][0].startswith("Fast charging of LFP batteries (07/12/2026) [")


# =============== un autre marché que l'électrique ===============

EV_WORDS = re.compile(r"électri|véhicul|voiture|batterie|recharge|\bborne|autonomie|\bMAD\b|AIVAM|immatricul|Maroc", re.IGNORECASE)
COFFEE = {"collected_on": "2026-12-24", "confidence": "moyenne", "source_name": "Source fictive", "verified": False}


@pytest.fixture
def coffee(client):
    """Second marché, dans un autre pays, sans aucun fait. Le projet électrique existe à côté."""
    client.post(f"/api/templates/{TEMPLATE}")
    domains = client.post("/api/domains/suggest", json={"market": {"fr": ["café en grains"], "ar": [" "]},
                                                       "competitors": ["Marque A", "Marque B"]}).json()
    project = client.post("/api/projects", json={
        "name": "Café en grains France", "goal": "Trouver un segment", "keywords": ["café en grains"],
        "competitors": ["Marque A", "Marque B"], "domains": domains, "geography": {"fr": ["France"]}, "country": "FR"})
    return {"project_id": project.json()["id"]}


def _coffee_fact(client, params, category, subject, metric, value, unit="", **more):
    fact = {**COFFEE, "category": category, "subject": subject, "metric": metric, "value": value, "unit": unit,
            "source_url": f"https://example.org/{subject}/{metric}".replace(" ", "-"), **more}
    assert client.post("/api/facts", params=params, json=fact).status_code == 201


def test_other_market_without_facts_says_so_and_borrows_nothing(client, coffee):
    report = client.get("/api/report", params=coffee).json()
    assert not [t for t in _texts(report) if EV_WORDS.search(t)]
    for number in range(1, 10):  # chaque partie sans donnée le dit
        assert any(b["type"] == "missing" for b in report["sections"][number - 1]["blocks"]), number
    assert not any(b["type"] == "bars" for s in report["sections"] for b in s["blocks"])


def test_other_market_builds_its_own_comparison(client, coffee):
    _coffee_fact(client, coffee, "marche", "France", "Ventes en grains", "500", "M EUR", period="2025", key_indicator=True,
                 definition="Ventes en grande distribution")
    for name, price, weight in (("Marque A Doux", "8", "500"), ("Marque B Fort", "12", "1000")):
        _coffee_fact(client, coffee, "modele", name, "Prix public", price, "EUR", segment="Grains")
        _coffee_fact(client, coffee, "modele", name, "Poids net", weight, "g", segment="Grains")
    _coffee_fact(client, coffee, "modele", "Marque A Import", "Prix public", "90", "MAD", segment="Grains")
    report = client.get("/api/report", params=coffee).json()
    texts = list(_texts(report))
    products = next(b for b in report["sections"][3]["blocks"] if b["type"] == "table")
    assert products["headers"] == ["Produit", "Prix", "Poids net"]
    assert any("prix médian des produits de la table (10 EUR)" in t for t in texts)  # le prix en MAD reste à part
    assert any("autre monnaie que EUR" in t and "Marque A Import" in t for t in texts)
    assert "Ventes en grande distribution" in texts

    settings = {"features": [{"label": "Poids", "metric": "poids", "unit": "g", "price_ratio": True}],
                "customer_topics": [{"name": "Goût", "words": ["goût", "arôme"]}], "missing_data": ["Ventes en ligne", " "]}
    assert client.put("/api/report-settings", params=coffee, json=settings).json()["missing_data"] == ["Ventes en ligne"]
    report = client.get("/api/report", params=coffee).json()
    products = next(b for b in report["sections"][3]["blocks"] if b["type"] == "table")
    assert products["headers"] == ["Produit", "Prix", "Poids", "EUR par g"]
    assert [row[-1] for row in products["rows"] if row[0] == "Marque A Doux"] == ["0,02"]
    assert "Ventes en ligne" in list(_texts(report))
    assert client.get("/api/export/report", params=coffee).content.startswith(b"%PDF")


def test_suggested_domains_search_the_chosen_country_only(client, coffee, monkeypatch):
    seen = []
    monkeypatch.setattr("src.acquisition.collector.collect", lambda source: seen.append(source) or [])
    project = next(p for p in client.get("/api/projects").json() if p["id"] == coffee["project_id"])
    assert client.post("/api/collect", json={**project, **coffee}).status_code == 200
    google = [s for s in seen if "news.google.com" in s.url]
    assert len(google) == 7 and all("gl=FR" in s.url and "ceid=FR%3Afr" in s.url for s in google)
    assert client.post("/api/domains/suggest", json={"market": {"fr": [" "]}}).status_code == 422


def test_facts_saved_with_a_former_category_still_load(client, coffee):
    fact = {**COFFEE, "category": "recharge", "subject": "Maroc", "metric": "Bornes", "value": "150", "unit": "bornes",
            "source_url": "https://example.org/x"}
    client.post("/api/facts", params=coffee, json=fact)
    [saved] = client.get("/api/facts", params=coffee).json()["facts"]
    assert (saved["category"], saved["segment"]) == ("technologie", "Recharge")
