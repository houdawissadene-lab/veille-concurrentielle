"""Vérifie que la démonstration est suffisamment riche pour être présentée."""
from src.intelligence.demo_data import make_demo_bundles
from src.intelligence.report import analyze_processed_bundles


def test_demo_couvre_quatre_semaines_et_deux_concurrents():
    bundles = make_demo_bundles()
    assert len(bundles) == 16
    report = analyze_processed_bundles(bundles)
    assert set(report["weekly_keyword_counts"]) == {
        "2026-W48", "2026-W49", "2026-W50", "2026-W51",
    }
    assert report["competitors"]["competitor_count"] == 2


def test_demo_montre_des_variations_et_des_swot_sources():
    report = analyze_processed_bundles(make_demo_bundles())
    statuses = {
        data["status"] for week in report["weekly_keyword_changes"].values()
        for data in week.values()
    }
    assert "hausse" in statuses
    assert "baisse" in statuses
    assert "nouveau" in statuses
    atlas_swot = report["swot_by_competitor"]["AtlasTech"]
    assert atlas_swot["swot"]["strengths"]
    assert atlas_swot["swot"]["weaknesses"]
    assert atlas_swot["swot"]["opportunities"]
    assert atlas_swot["swot"]["threats"]
    assert all(
        source_id in atlas_swot["sources"]
        for findings in atlas_swot["swot"].values()
        for finding in findings
        for source_id in finding["source_ids"]
    )
