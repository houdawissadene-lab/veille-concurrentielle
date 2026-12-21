"""run() sans réseau : filtre des flux de médias."""
from src import pipeline
from src.common.models import RawDocument, Source
from src.storage.database import Storage


def test_media_garde_seulement_les_articles_sur_le_sujet(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "Storage", lambda dry_run=False: Storage(path=tmp_path / "v.json"))
    monkeypatch.setattr("src.acquisition.collector.collect", lambda source: [
        RawDocument(source.name, f"https://{source.name}/{i}", title, "")
        for i, title in enumerate(["Adidas en hausse", "Nike recrute", "La météo"])])
    summary = pipeline.run(["adidas"], competitors=["Nike"], sources=[
        Source("media", "https://media/rss", "media"), Source("autre", "https://autre/rss", "rss")])
    assert [(s["read"], s["documents"]) for s in summary] == [(3, 2), (3, 3)]
