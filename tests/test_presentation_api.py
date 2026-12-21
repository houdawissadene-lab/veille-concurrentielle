"""Tests de l'API de présentation (frontend Next.js), sans base réelle."""
import pytest
from fastapi.testclient import TestClient

from src.common.models import CleanDocument
from src.presentation import api, services
from src.storage.database import Storage


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Stockage local vide dans un dossier temporaire."""
    monkeypatch.setattr(services, "Storage", lambda: Storage(path=tmp_path / "veille.json"))
    return TestClient(api.app)


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_results_sans_donnees(client):
    data = client.get("/api/results").json()
    assert data["raw_count"] == 0
    assert data["clean_count"] == 0
    assert data["validity_rate"] == 100.0
    assert data["documents"] == []


def test_dashboard_demo_contient_concurrents_et_swot(client):
    data = client.get("/api/dashboard", params={"source": "demo"}).json()
    assert data["source"] == "demo"
    assert data["competitors"]["competitor_count"] == 2
    assert set(data["swot_by_competitor"]) == {"AtlasTech", "NovaData"}
    assert data["weekly_keyword_changes"]
    assert data["availability"] == {
        "documents": True, "dates": True, "competitors": True, "prices": True}
    assert data["latest_publication"].startswith("2026-12-14")


def test_dashboard_stockage_vide(client):
    data = client.get("/api/dashboard").json()
    assert data["document_count"] == 0
    assert data["weekly_keyword_counts"] == {}
    assert data["availability"] == {
        "documents": False, "dates": False, "competitors": False, "prices": False}
    assert data["latest_publication"] is None


def test_dashboard_source_inconnue_refusee(client):
    assert client.get("/api/dashboard", params={"source": "web"}).status_code == 422


def test_collect_appelle_le_pipeline_avec_les_mots_cles(client, monkeypatch):
    calls = []
    monkeypatch.setattr(api, "run", lambda keywords: calls.append(keywords))
    response = client.post("/api/collect", json={"keywords": [" AI ", "", "cloud"]})
    assert response.status_code == 200
    assert calls == [["AI", "cloud"]]
    assert response.json()["run"]["status"] == "Succès"


def test_collect_sans_mot_cle_refuse(client, monkeypatch):
    monkeypatch.setattr(api, "run", lambda keywords: pytest.fail("ne doit pas être appelé"))
    assert client.post("/api/collect", json={"keywords": ["  "]}).status_code == 422


def test_collect_echec_du_pipeline_signale(client, monkeypatch):
    def boom(keywords):
        raise RuntimeError("source injoignable")
    monkeypatch.setattr(api, "run", boom)
    assert client.post("/api/collect", json={"keywords": ["AI"]}).json()["run"]["status"] == "Échec"


def test_export_csv_en_tete(client):
    response = client.get("/api/export/csv")
    assert response.status_code == 200
    assert response.text.lstrip("\ufeff").splitlines()[0] == "title,source,url,published,keywords,content"
    assert "attachment; filename=veille_" in response.headers["content-disposition"]


def test_documents_to_bundles_garde_mots_cles_et_dates():
    doc = CleanDocument("Flux", "https://example.org/a", "Titre", "Texte",
                        "2026-12-14T08:00:00", ["cloud"])
    bundle = services.documents_to_bundles([doc])[0]
    assert bundle["document_record"]["keywords_found"] == ["cloud"]
    assert bundle["published_at"] == "2026-12-14T08:00:00"
    assert bundle["competitor"] is None


def test_availability_documents_sans_prix_ni_concurrent():
    doc = CleanDocument("Flux", "https://example.org/a", "Titre", "Texte",
                        "2026-12-14T08:00:00", ["cloud"])
    result = services.availability(services.documents_to_bundles([doc]))
    assert result == {"documents": True, "dates": True, "competitors": False, "prices": False}


def test_alerts_demo_seuil_par_defaut(client):
    data = client.get("/api/alerts", params={"source": "demo"}).json()
    assert data["threshold_pct"] == 10.0
    levels = {(a["keyword"], a["level"]) for a in data["alerts"]}
    assert levels == {("cloud", "baisse"), ("innovation", "variation"), ("pricing", "opportunite")}


def test_alerts_seuil_eleve_garde_seulement_les_nouveautes(client):
    data = client.get("/api/alerts", params={"source": "demo", "threshold": 200}).json()
    assert [a["level"] for a in data["alerts"]] == ["opportunite"]


def test_alerts_niveau_inconnu_refuse(client):
    response = client.get("/api/alerts", params={"source": "demo", "level": "panique"})
    assert response.status_code == 422


def test_alerts_sans_donnees(client):
    assert client.get("/api/alerts").json()["alerts"] == []


def test_export_pdf_nom_normalise(client):
    response = client.get("/api/export/pdf", params={"source": "demo", "project": "Électronique Maroc"})
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert "filename=rapport_electronique_maroc_" in response.headers["content-disposition"]


def test_export_pdf_sans_donnees(client):
    response = client.get("/api/export/pdf")
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")
