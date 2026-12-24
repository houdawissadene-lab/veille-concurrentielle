"""Modèle de projet, journal des recherches, relance et faits, à travers l'API (sans réseau)."""
import pytest
from fastapi.testclient import TestClient

from src import pipeline
from src.acquisition.gdelt import SourceUnavailable
from src.common.models import RawDocument
from src.presentation import api, services
from src.storage.database import Storage

TEMPLATE = "vehicules-electriques-maroc"
RECHARGE = {"name": "Recharge", "terms": {"fr": ["bornes"], "ar": ["الشحن"]}}
SETTINGS = {"keywords": ["voiture électrique"], "source_types": ["rss"], "domains": [RECHARGE],
            "geography": {"fr": ["Maroc"]}}


class Web:
    """Faux web : titres renvoyés par les recherches par domaine, et adresses interrogées."""
    def __init__(self):
        self.titles, self.down, self.asked = ["Une station à Rabat"], set(), []

    def collect(self, source):
        self.asked.append(source.url)
        if source.name in self.down:
            raise SourceUnavailable("en panne")
        if source.type == "gdelt":
            raise SourceUnavailable("GDELT ne répond pas")
        if source.type == "media":
            return []
        return [RawDocument(source.name, f"https://example.org/{t}", t, "", "Mon, 14 Dec 2026 08:00:00 GMT")
                for t in self.titles]


@pytest.fixture
def web(monkeypatch):
    web = Web()
    monkeypatch.setattr("src.acquisition.collector.collect", web.collect)
    return web


@pytest.fixture
def client(tmp_path, monkeypatch, web):
    path = tmp_path / "veille.json"
    monkeypatch.setattr(services, "Storage", lambda: Storage(path=path))
    monkeypatch.setattr(pipeline, "Storage", lambda dry_run=False: Storage(path=path))
    return TestClient(api.app)


@pytest.fixture
def project(client):
    return client.post("/api/projects", json={"name": "Auto", **SETTINGS}).json()["id"]


def collect(client, project):
    return client.post("/api/collect", json={"project_id": project, **SETTINGS}).json()


def log(client, project, run_id):
    return client.get(f"/api/runs/{run_id}", params={"project_id": project})


def replay(client, project, run_id):
    return client.post(f"/api/runs/{run_id}/replay", params={"project_id": project})


@pytest.fixture(autouse=True)
def distinct_run_ids(monkeypatch):
    """Les identifiants de collecte sont à la seconde près : une horloge qui avance."""
    from datetime import datetime, timedelta

    class Clock(datetime):
        ticks = 0

        @classmethod
        def now(cls, tz=None):
            Clock.ticks += 1
            return datetime(2026, 12, 24, 9, 0, tzinfo=tz) + timedelta(seconds=Clock.ticks)
    monkeypatch.setattr(api, "datetime", Clock)


def test_projet_cree_depuis_le_modele(client):
    assert [t["id"] for t in client.get("/api/templates").json()] == [TEMPLATE]
    created = client.post(f"/api/templates/{TEMPLATE}")
    assert created.status_code == 201
    assert len(created.json()["domains"]) == 7 and created.json()["fact_count"] > 0
    assert client.post(f"/api/templates/{TEMPLATE}").status_code == 409
    assert client.post("/api/templates/absent").status_code == 404


def test_article_garde_grace_a_son_domaine(client, project):
    """Le titre ne cite aucun mot-clé, mais la recherche du domaine l'a trouvé dans le texte."""
    snapshot = collect(client, project)["snapshot"]
    assert [d["title"] for d in snapshot["documents"]] == ["Une station à Rabat"]
    # Domaine retiré du projet : l'article n'est plus affiché.
    client.put(f"/api/projects/{project}", json={"name": "Auto", "keywords": ["voiture électrique"]})
    assert client.get("/api/results", params={"project_id": project}).json()["documents"] == []


def test_pas_de_recherche_de_secours_avec_des_domaines(client, project, web):
    collect(client, project)
    assert sum("news.google.com" in url for url in web.asked) == 2  # une par langue


def test_journal_et_relance_des_memes_recherches(client, project, web):
    first = collect(client, project)["run"]
    entry = log(client, project, first["id"]).json()
    searches = [q for q in entry["queries"] if q["domain"]]
    assert [(q["language"], q["query"]) for q in searches] == [
        ("fr", '("bornes") ("Maroc") when:90d'), ("ar", '("الشحن") when:90d')]
    assert entry["changes"] is None  # rien à comparer

    asked, web.asked = web.asked, []
    web.titles = ["Une station à Rabat", "Une station à Fès"]
    second = replay(client, project, first["id"]).json()["run"]
    assert web.asked == asked
    assert second["replay_of"] == first["id"]
    changes = log(client, project, second["id"]).json()["changes"]
    assert (changes["new_count"], changes["gone_count"], changes["same_count"]) == (1, 0, 1)
    assert changes["new"][0]["title"] == "Une station à Fès"

    web.titles = ["Une station à Fès"]
    third = replay(client, project, second["id"]).json()["run"]
    assert log(client, project, third["id"]).json()["changes"]["gone"][0]["title"] == "Une station à Rabat"


def test_une_recherche_en_panne_ne_compte_pas_dans_la_comparaison(client, project, web):
    first = collect(client, project)["run"]
    web.down = {"Google News : Recharge (ar)"}
    web.titles = ["Une station à Fès"]
    second = replay(client, project, first["id"]).json()["run"]
    changes = log(client, project, second["id"]).json()["changes"]
    assert (changes["new_count"], changes["gone_count"]) == (1, 1)
    # Les deux recherches et GDELT sont dans le journal : seule la recherche en français a répondu deux fois.
    third_down = {"Google News : Recharge (fr)"}
    web.down = third_down
    third = replay(client, project, second["id"]).json()["run"]
    assert log(client, project, third["id"]).json()["changes"]["compared_queries"] == changes["compared_queries"] - 1
    assert log(client, project, third["id"]).json()["changes"]["new_count"] == 0


def test_collecte_inconnue_ou_sans_journal(client, project):
    assert log(client, project, "run-absent").status_code == 404
    with services.open_storage() as storage:
        api.projects.add_run(storage, project, {"id": "run-ancien", "status": "Succès", "started_at": "x"})
    assert log(client, project, "run-ancien").json()["queries"] == []
    assert replay(client, project, "run-ancien").status_code == 422


def test_liste_des_projets_sans_le_detail(client, project):
    collect(client, project)
    listed = next(p for p in client.get("/api/projects").json() if p["id"] == project)
    assert "facts" not in listed and "queries" not in listed["runs"][0]
    assert listed["runs"][0]["logged"] is True


FACT = {"category": "technologie", "subject": "Maroc", "metric": "Bornes", "value": "600", "unit": "bornes",
        "source_name": "TelQuel", "source_url": "https://telquel.ma/x", "collected_on": "2026-12-24",
        "confidence": "faible"}


def test_ajouter_modifier_supprimer_un_fait(client, project):
    params = {"project_id": project}
    assert client.post("/api/facts", params=params, json=FACT).json() == {"added": 1, "updated": 0}
    fact = client.get("/api/facts", params=params).json()["facts"][0]
    changed = client.put(f"/api/facts/{fact['id']}", params=params, json={**FACT, "value": "650", "verified": True})
    assert (changed.json()["id"], changed.json()["value"], changed.json()["verified"]) == (fact["id"], "650", True)

    # Enregistrer les réglages du projet ou lancer une collecte ne touche pas aux faits.
    client.put(f"/api/projects/{project}", json={"name": "Auto", "keywords": ["x"]})
    collect(client, project)
    assert len(client.get("/api/facts", params=params).json()["facts"]) == 1

    assert "TelQuel" in client.get("/api/export/facts", params=params).text
    assert client.delete(f"/api/facts/{fact['id']}", params=params).status_code == 204
    assert client.delete(f"/api/facts/{fact['id']}", params=params).status_code == 404
    assert client.put("/api/facts/absent", params=params, json=FACT).status_code == 404


def test_erreurs_de_saisie_lisibles(client, project):
    params = {"project_id": project}
    refused = client.post("/api/facts", params=params, json={**FACT, "source_url": "telquel", "confidence": "?"})
    assert refused.status_code == 422
    assert "source_url : l'adresse de la source" in refused.json()["detail"]
    imported = client.post("/api/facts/import", params=params, json={"csv": "category,subject\nmarche,Maroc"})
    assert imported.status_code == 422 and "Colonnes manquantes" in imported.json()["detail"]
    assert client.get("/api/facts", params=params).json()["facts"] == []
