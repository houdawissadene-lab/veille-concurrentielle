"""Projets : réglages, collectes et exports séparés (sans réseau ni base réelle)."""
import pytest
from fastapi.testclient import TestClient

from src import pipeline
from src.common.models import RawDocument
from src.presentation import api, services
from src.storage.database import Storage


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "veille.json"
    monkeypatch.setattr(services, "Storage", lambda: Storage(path=path))
    monkeypatch.setattr(pipeline, "Storage", lambda dry_run=False: Storage(path=path))
    # Chaque collecte renvoie le même article, qui cite les concurrents des deux projets.
    monkeypatch.setattr("src.acquisition.collector.collect", lambda source: [
        RawDocument(source.name, "https://example.org/1", "Nike et OpenAI", "adidas, cloud",
                    "Mon, 14 Dec 2026 08:00:00 GMT")])
    return TestClient(api.app)


def create(client, name, **settings):
    return client.post("/api/projects", json={"name": name, **settings})


def collect(client, project_id, **settings):
    return client.post("/api/collect", json={"project_id": project_id, **settings}).json()


def test_premier_projet_cree_une_seule_fois(client):
    assert [p["id"] for p in client.get("/api/projects").json()] == ["web_ui"]
    assert len(client.get("/api/projects").json()) == 1


def test_creer_modifier_et_refuser_un_nom_deja_pris(client):
    project = create(client, " Baskets ", keywords=["adidas", " "]).json()
    assert (project["name"], project["keywords"]) == ("Baskets", ["adidas"])
    assert create(client, "baskets").status_code == 409
    assert create(client, "  ").status_code == 422
    url = f"/api/projects/{project['id']}"
    assert client.put(url, json={"name": "Baskets", "competitors": ["Nike"]}).status_code == 200
    assert client.put(url, json={"name": "Mon premier projet"}).status_code == 409
    saved = client.get("/api/projects").json()[1]
    assert (saved["competitors"], saved["document_count"]) == (["Nike"], 0)


def test_projet_inconnu(client):
    assert client.get("/api/results", params={"project_id": "p_absent"}).status_code == 404
    assert client.post("/api/collect", json={"project_id": "p_absent", "keywords": ["x"]}).status_code == 404
    assert client.delete("/api/projects/p_absent").status_code == 404


def test_deux_projets_ne_se_melangent_pas(client):
    baskets, ia = (create(client, name).json()["id"] for name in ("Baskets", "IA"))
    collect(client, baskets, keywords=["adidas"], competitors=["Nike"])
    collect(client, ia, keywords=["cloud"], competitors=["OpenAI"])

    for project_id, keyword, competitor in ((baskets, "adidas", "Nike"), (ia, "cloud", "OpenAI")):
        params = {"project_id": project_id}
        results = client.get("/api/results", params=params).json()
        assert results["raw_count"] >= results["clean_count"] == 1
        assert list(results["trends"]) == [keyword]
        dashboard = client.get("/api/dashboard", params=params).json()
        assert [c["competitor"] for c in dashboard["competitors"]["competitors"]] == [competitor]
        assert keyword in client.get("/api/export/csv", params=params).text
        assert client.get("/api/export/pdf", params=params).content.startswith(b"%PDF")

    projects = {p["id"]: p for p in client.get("/api/projects").json()}
    assert projects["web_ui"]["document_count"] == 0
    assert projects[ia]["competitors"] == ["OpenAI"]  # réglages enregistrés par la collecte
    assert len(projects[ia]["runs"]) == 1


def test_supprimer_un_projet_garde_les_autres(client):
    baskets, ia = (create(client, name).json()["id"] for name in ("Baskets", "IA"))
    collect(client, baskets, keywords=["adidas"])
    collect(client, ia, keywords=["cloud"])
    assert client.delete(f"/api/projects/{baskets}").status_code == 204
    assert [p["id"] for p in client.get("/api/projects").json()] == ["web_ui", ia]
    with services.open_storage() as storage:
        assert storage.load_raw(baskets) == [] and storage.load_bundles(baskets) == []
        assert len(storage.load_bundles(ia)) == 1


def test_seuls_les_reglages_actuels_sont_affiches(client):
    """Changer les mots-clés d'un projet ne laisse pas ceux des anciennes collectes à l'écran."""
    project_id = create(client, "Baskets").json()["id"]
    params = {"project_id": project_id}
    run = collect(client, project_id, keywords=["adidas"], competitors=["Nike"])["run"]
    assert (run["keywords"], run["competitors"]) == (["adidas"], ["Nike"])
    assert run["saved"] == 1  # documents de cette collecte, pas le total du projet
    url = f"/api/projects/{project_id}"

    changed = client.put(url, json={"name": "Baskets", "keywords": ["cloud"], "competitors": ["OpenAI"]}).json()
    assert changed["document_count"] == 1
    assert list(client.get("/api/results", params=params).json()["trends"]) == ["cloud"]
    dashboard = client.get("/api/dashboard", params=params).json()
    assert [c["competitor"] for c in dashboard["competitors"]["competitors"]] == ["OpenAI"]
    assert "adidas" not in str(dashboard["weekly_keyword_changes"])

    client.put(url, json={"name": "Baskets", "keywords": ["shoes"]})
    hidden = client.get("/api/results", params=params).json()
    assert (hidden["clean_count"], hidden["hidden_count"], hidden["documents"]) == (0, 1, [])
    with services.open_storage() as storage:
        assert len(storage.load_bundles(project_id)) == 1  # rien n'est supprimé
