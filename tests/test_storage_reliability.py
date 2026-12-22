"""Fiabilité du stockage : identifiants stables, historique, écriture et repli en local."""
import json

import pytest

from src.common.models import RawIngestionItem
from src.processing.classifier import classify_record
from src.processing.deduplicator import compute_content_hash
from src.processing.enricher import enrich_and_bundle
from src.processing.integrator import integrate_item
from src.storage.database import Storage


def _item(price=None):
    return RawIngestionItem(
        watch_id="project-1", keywords=["cloud"],
        source={"name": "Example", "type": "rss", "url": "https://example.com/a#section",
                "collected_at": "2026-12-12T10:00:00Z"},
        raw_payload={"title": "Cloud platform", "body": "Cloud services news", "price": price})


def _bundle(price=None, sequence_index=1):
    item = _item(price)
    digest = compute_content_hash(item.raw_payload.title, item.raw_payload.body)
    record = integrate_item(item, digest, sequence_index)
    return enrich_and_bundle(record, classify_record(record.full_text, [], ["cloud"]))


def test_identifiant_stable_quel_que_soit_l_ordre():
    assert _bundle(sequence_index=1).record_id == _bundle(sequence_index=99).record_id


def test_historique_seulement_si_une_valeur_change(tmp_path):
    path = tmp_path / "nested" / "veille.json"
    for price in (10, 10, 12, 10):  # le texte, donc l'identifiant, reste le même
        storage = Storage(path)
        storage.save_bundle(_bundle(price))
        storage.close()
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert len(saved["records"]) == 1
    assert [h["price"] for h in saved["history"]] == [10, 12, 10]
    assert [f.name for f in path.parent.iterdir()] == ["veille.json"]  # pas de fichier temporaire oublié


def test_ecriture_interrompue_garde_l_ancien_fichier(tmp_path, monkeypatch):
    path = tmp_path / "veille.json"
    storage = Storage(path)
    storage.save_raw(_item())
    storage.close()

    def cut(*args, **kwargs):
        raise OSError("coupure")

    storage = Storage(path)
    storage.save_bundle(_bundle())
    monkeypatch.setattr("pathlib.Path.replace", cut)
    with pytest.raises(OSError):
        storage.close()
    assert len(Storage(path).load_raw()) == 1


@pytest.mark.parametrize("env, databases, data_lake", [
    ({"MONGO_URI": "m", "POSTGRES_DSN": "p"}, True, True),  # S3_URL a une valeur par défaut
    ({"MONGO_URI": "m", "POSTGRES_DSN": "en panne", "S3_URL": "s"}, False, False),
    ({"MONGO_URI": "m", "S3_URL": "s"}, False, False),
    ({"S3_URL": "s"}, False, True),
    ({}, False, False),
])
def test_bases_utilisees_ensemble_ou_pas_du_tout(monkeypatch, env, databases, data_lake):
    for name in ("MONGO_URI", "POSTGRES_DSN", "S3_URL"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)

    def connect(self, mongo_uri, postgres_dsn):
        if postgres_dsn == "en panne":
            raise ConnectionError
        self.db = self.pg = "connecté"

    monkeypatch.setattr(Storage, "_connect_databases", connect)
    monkeypatch.setattr(Storage, "_connect_data_lake", lambda self: "s3")
    storage = Storage()
    assert (storage.db is not None, storage.pg is not None, storage.s3 is not None) == (databases, databases, data_lake)
