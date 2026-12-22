"""Analyse détaillée par règles : thèmes, ton, part de mentions, articles à lire et SWOT."""
from src.intelligence.insights import detailed_insights, detailed_swot


def bundle(i, title, competitors=(), day="2026-12-15", keywords=(), source="Google News : x"):
    return {"record_id": f"r{i}", "source_name": source, "source_url": f"https://e.org/{i}",
            "published_at": f"{day}T08:00:00+00:00", "competitor": competitors[0] if competitors else None,
            "document_record": {"title": title, "clean_text": title, "competitors": list(competitors),
                                "keywords_found": list(keywords)}}


ROWS = [
    bundle(1, "Nike dévoile une nouvelle basket - Média A", ["Nike"]),
    bundle(2, "Black Friday : -40 % sur les Nike et adidas - Média B", ["Nike", "adidas"]),
    bundle(3, "adidas accusé de contrefaçon devant le tribunal - Média C", ["adidas"], "2026-12-08"),
    bundle(4, "Le tribunal juge adidas accusé de contrefaçon - Média D", ["adidas"], "2026-12-08"),
    bundle(5, "Une paire chute de 40% - Média A"),
]


def test_themes_ton_et_part_de_mentions():
    result = detailed_insights(ROWS, {}, "2026-W51")
    themes = {t["theme"]: t for t in result["themes"]}
    assert themes["Prix et promotions"]["by_competitor"] == {"adidas": 1, "Nike": 1}
    assert themes["Justice et réglementation"]["count"] == 2
    shares = {c["competitor"]: c for c in result["competitors"]}
    assert (shares["adidas"]["documents"], shares["adidas"]["share_pct"]) == (3, 60.0)
    assert shares["Nike"]["last_week"]["count"] == 2
    # « chute de 40% » est une baisse de prix, pas une mauvaise nouvelle.
    assert result["tone"] == {"positif": 0, "negatif": 2, "indetermine": 3}


def test_un_sujet_repris_par_plusieurs_medias_passe_en_premier():
    first = detailed_insights(ROWS, {}, None)["highlights"][0]
    assert (first["media_count"], first["reasons"][0]) == (2, "repris par 2 médias")
    assert first["publisher"] in ("Média C", "Média D")


def test_resume_reprend_les_chiffres():
    changes = {"2026-W51": {"basket": {"count": 1, "previous_count": 4, "change": -3}}}
    text = " ".join(detailed_insights(ROWS, changes, "2026-W51")["summary"])
    assert "5 articles publiés entre le 08/12/2026 et le 15/12/2026, venant de 4 médias" in text
    assert "adidas est le concurrent le plus cité, avec 60 % des mentions" in text
    assert "« basket » : 4 puis 1 mention" in text


def test_aucun_document():
    result = detailed_insights([], {}, None)
    assert (result["summary"], result["competitors"], result["highlights"]) == ([], [], [])


def test_swot_regroupe_les_articles_par_signal():
    result = detailed_swot("adidas", ROWS)
    assert result["swot"]["threats"] == [
        {"statement": "Justice et réglementation : 2 articles", "count": 2, "source_ids": ["r3", "r4"]}]
    assert result["sources"]["r3"]["url"] == "https://e.org/3"
    assert result["swot"]["strengths"] == []
