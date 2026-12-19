"""Tests I2-I4 : tendances hebdomadaires."""
import pytest

from src.intelligence.analyzer import complete_weekly_trends, weekly_trend_changes


def test_vide():
    assert complete_weekly_trends({}) == {}
    assert weekly_trend_changes({}) == {}


def test_semaines_et_mots_cles_absents():
    assert complete_weekly_trends({"2026-W49": {"AI": 2}, "2026-W51": {"cloud": 3}}) == {
        "2026-W49": {"AI": 2, "cloud": 0},
        "2026-W50": {"AI": 0, "cloud": 0},
        "2026-W51": {"AI": 0, "cloud": 3},
    }


def test_passage_nouvel_an():
    result = complete_weekly_trends({"2025-W52": {"AI": 1}, "2026-W02": {"AI": 2}})
    assert list(result) == ["2025-W52", "2026-W01", "2026-W02"]


def test_variations_et_statuts():
    data = {
        "2026-W49": {"AI": 2, "cloud": 0},
        "2026-W50": {"AI": 4, "cloud": 3},
        "2026-W51": {"AI": 2, "cloud": 3},
    }
    result = weekly_trend_changes(data)
    assert result["2026-W49"]["AI"]["status"] == "initial"
    assert result["2026-W50"]["AI"]["change"] == 2
    assert result["2026-W50"]["AI"]["pct_change"] == 100.0
    assert result["2026-W50"]["AI"]["status"] == "hausse"
    assert result["2026-W50"]["cloud"]["pct_change"] is None
    assert result["2026-W50"]["cloud"]["status"] == "nouveau"
    assert result["2026-W51"]["AI"]["status"] == "baisse"
    assert result["2026-W51"]["cloud"]["status"] == "stable"


def test_semaine_manquante_entrainne_baisse_et_rebond():
    result = weekly_trend_changes({"2026-W49": {"AI": 2}, "2026-W51": {"AI": 3}})
    assert result["2026-W50"]["AI"]["change"] == -2
    assert result["2026-W50"]["AI"]["pct_change"] == -100.0
    assert result["2026-W51"]["AI"]["pct_change"] is None


def test_seuil_stabilite():
    result = weekly_trend_changes(
        {"2026-W49": {"AI": 100}, "2026-W50": {"AI": 103}},
        stable_threshold_pct=5,
    )
    assert result["2026-W50"]["AI"]["status"] == "stable"


def test_seuil_invalide():
    with pytest.raises(ValueError):
        weekly_trend_changes({}, stable_threshold_pct=-1)
