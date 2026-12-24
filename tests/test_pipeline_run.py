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


def test_google_news_abandonne_apres_deux_refus_de_suite(tmp_path, monkeypatch):
    from src.acquisition.gdelt import SourceUnavailable
    monkeypatch.setattr(pipeline, "Storage", lambda dry_run=False: Storage(path=tmp_path / "v.json"))
    asked = []

    def collect(source):
        asked.append(source.name)
        if source.name in ("b", "d", "e"):
            raise SourceUnavailable("refus")
        return [RawDocument(source.name, "https://a.ma/1", "Le même titre", "")]
    monkeypatch.setattr("src.acquisition.collector.collect", collect)
    summary = pipeline.run(["x"], sources=[
        Source(name, f"https://news.google.com/rss/search?q={name}") for name in "abcdef"])
    assert asked == list("abcde")  # b seul ne suffit pas ; d puis e, si
    assert [s["error"] for s in summary] == ["", "refus", "", "refus", "refus", "refus"]
    assert len(summary[2]["record_ids"]) == 1 and summary[2]["saved"] == 0  # doublon, mais trouvé aussi par c
