"""Tests de l'API de présentation (frontend Next.js), sans base réelle."""
import pytest
from fastapi.testclient import TestClient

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
    monkeypatch.setattr(api, "run", lambda keywords, **kw: calls.append(keywords) or [])
    response = client.post("/api/collect", json={"keywords": [" AI ", "", "cloud"]})
    assert response.status_code == 200
    assert calls == [["AI", "cloud"]]
    assert response.json()["run"]["status"] == "Succès"


def test_collect_sans_mot_cle_refuse(client, monkeypatch):
    monkeypatch.setattr(api, "run", lambda keywords, **kw: pytest.fail("ne doit pas être appelé"))
    assert client.post("/api/collect", json={"keywords": ["  "]}).status_code == 422


def test_collect_echec_du_pipeline_signale(client, monkeypatch):
    def boom(keywords, **kw):
        raise RuntimeError("source injoignable")
    monkeypatch.setattr(api, "run", boom)
    assert client.post("/api/collect", json={"keywords": ["AI"]}).json()["run"]["status"] == "Échec"


def test_export_csv_en_tete(client):
    response = client.get("/api/export/csv")
    assert response.status_code == 200
    assert response.text.lstrip("\ufeff").splitlines()[0] == "title,source,url,published,keywords,content"
    assert "attachment; filename=veille_" in response.headers["content-disposition"]


def test_availability_documents_sans_prix_ni_concurrent():
    bundle = {"published_at": "2026-12-14T08:00:00", "competitor": None, "price": None}
    assert services.availability([bundle]) == {
        "documents": True, "dates": True, "competitors": False, "prices": False}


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


def test_sources_listees_et_reglages_pris_en_charge(client):
    data = client.get("/api/sources").json()
    assert {"name": "Exemple local", "url": "data/samples/feed.xml", "type": "rss"} in data["sources"]
    assert data["supported"]["source_types"] == ["rss", "html", "social_api"]
    assert data["supported"]["social_platforms"] == ["Mastodon"]
    assert set(data["supported"]["unavailable_platforms"]) == {"Reddit", "Bluesky"}


def test_collect_transmet_les_reglages_et_signale_les_ignores(client, monkeypatch):
    calls = []

    def fake_run(keywords, sources, competitors, watch_id, country):
        calls.append((sources, competitors))
        return [{"name": s.name, "type": s.type, "url": s.url, "documents": 0, "saved": 0} for s in sources]

    monkeypatch.setattr(api, "run", fake_run)
    data = client.post("/api/collect", json={
        "keywords": ["adidas"], "competitors": [" Nike ", ""], "source_types": ["html", "social_api"],
        "urls": ["https://example.org/a", "data/secret.xml"],
        "social_platforms": ["Mastodon", "Reddit"]}).json()
    sources, competitors = calls[0]
    assert competitors == ["Nike"]
    assert [(s.type, s.name) for s in sources] == [
        ("mastodon", "Mastodon : #nike"), ("mastodon", "Mastodon : #adidas"), ("html", "example.org")]
    assert data["keyword_matches"] == 0
    assert data["ignored_settings"] == ["réseaux sociaux Reddit", "URLs invalides data/secret.xml"]
    assert len(data["sources"]) == 3


def test_collecte_jusqu_au_swot(client, tmp_path, monkeypatch):
    """Parcours complet sans réseau : les concurrents repérés arrivent dans le tableau de bord."""
    from src import pipeline
    from src.common.models import RawDocument
    monkeypatch.setattr(pipeline, "Storage", lambda dry_run=False: Storage(path=tmp_path / "veille.json"))
    monkeypatch.setattr("src.acquisition.collector.collect", lambda source: [
        RawDocument(source.name, "https://example.org/1", "Nike mise sur l'innovation", "Face à adidas et Puma",
                    "Mon, 14 Dec 2026 08:00:00 GMT")])
    data = client.post("/api/collect", json={
        "keywords": ["adidas"], "competitors": ["Nike", "Puma", "Asics"], "source_types": ["rss"]}).json()
    assert data["run"]["status"] == "Succès"
    assert data["keyword_matches"] == 1
    dashboard = client.get("/api/dashboard").json()
    assert [c["competitor"] for c in dashboard["competitors"]["competitors"]] == ["Nike", "Puma"]
    assert dashboard["competitors"]["total_documents_with_competitor"] == 1
    assert dashboard["swot_by_competitor"]["Nike"]["swot"]["strengths"]


def test_semaine_de_reference_exclut_la_semaine_en_cours():
    from datetime import date
    weeks = ["2026-W06", "2026-W51", "2026-W52"]
    assert services.reference_week(weeks, date(2026, 12, 21)) == "2026-W51"   # lundi W52
    assert services.reference_week(weeks, date(2026, 12, 28)) == "2026-W52"   # W52 terminée
    assert services.reference_week(["2026-W52"], date(2026, 12, 21)) is None


def test_dashboard_stockage_ignore_semaine_en_cours(monkeypatch):
    from datetime import date
    bundles = [{"source_url": f"https://example.org/{i}", "published_at": day,
                "document_record": {"keywords_found": ["adidas"]}}
               for i, day in enumerate(["2026-12-14T08:00:00", "2026-12-15T08:00:00", "2026-12-21T08:00:00"])]
    monkeypatch.setattr(services, "load_bundles", lambda *args: bundles)
    data = services.dashboard("stockage", today=date(2026, 12, 21))
    assert data["current_week"] == "2026-W52"
    assert data["reference_week"] == "2026-W51"
    assert data["weekly_keyword_changes"]["2026-W52"]["adidas"]["status"] == "baisse"  # calcul Intelligence inchangé
