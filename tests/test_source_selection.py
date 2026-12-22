"""Choix des sources d'une collecte (sans réseau)."""
from urllib.parse import parse_qs, urlparse

from src.sources.selection import MAX_QUERIES, news_sources, select_sources


def query(source):
    return parse_qs(urlparse(source.url).query)["q"][0]


def test_rss_cherche_dans_gdelt_les_concurrents_puis_les_mots_cles():
    sources = [s for s in select_sources(["adidas samba", "sneakers", "AI"], ["Nike"]) if s.type == "gdelt"]
    queries = [parse_qs(urlparse(s.url).query)["query"][0] for s in sources]
    # Un mot trop court ferait refuser toute la recherche ; guillemets seulement pour une expression.
    assert queries == ["Nike (sourcelang:french OR sourcelang:english)",
                       '("adidas samba" OR sneakers) (sourcelang:french OR sourcelang:english)']


def test_google_news_en_secours():
    sources = news_sources(["adidas", "samba"], ["Nike"])
    assert [query(s) for s in sources] == [
        '"Nike" ("adidas" OR "samba") when:90d', '"adidas" when:90d', '"samba" when:90d']
    assert all(s.type == "rss" for s in sources)


def test_exemple_local_seulement_sans_source_web(monkeypatch, tmp_path):
    assert not any(s.url.startswith("data/") for s in select_sources(["adidas"]))
    monkeypatch.setattr("src.sources.selection.gdelt_sources", lambda *a: [])
    monkeypatch.setattr("src.sources.selection.MEDIA_FILE", tmp_path / "medias.json")
    (tmp_path / "medias.json").write_text("[]", encoding="utf-8")
    assert [s.name for s in select_sources(["adidas"])] == ["Exemple local"]


def test_urls_personnalisees_web_seulement():
    sources = select_sources(["x"], source_types=["html"], custom_url_type="rss",
                             urls=["https://a.com/feed", "https://a.com/feed", "/etc/passwd", "file:///etc/passwd"])
    assert [(s.name, s.type) for s in sources] == [("a.com", "rss")]


def test_reddit_n_ajoute_aucune_source():
    assert select_sources(["x"], source_types=["social_api"], social_platforms=["Reddit"]) == []


def test_mastodon_un_hashtag_par_terme():
    sources = select_sources(["adidas samba"], ["Nike"], source_types=["social_api"], social_platforms=["Mastodon"])
    assert [s.name for s in sources] == ["Mastodon : #nike", "Mastodon : #adidassamba"]


def test_nombre_de_recherches_limite():
    assert len(news_sources([f"mot{i}" for i in range(30)], [])) == MAX_QUERIES


def test_flux_de_medias_avec_rss_seulement():
    medias = [s for s in select_sources(["adidas"]) if s.type == "media"]
    assert medias and all(s.url.startswith("https://") for s in medias)
    assert not any(s.type == "media" for s in select_sources(["adidas"], source_types=["html"]))
