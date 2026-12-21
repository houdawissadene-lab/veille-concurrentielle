"""Tests des règles d'alerte (src/presentation/alerts.py)."""
import pytest

from src.presentation.alerts import AlertRules, evaluate_alerts


def change(count, previous, status):
    pct = None if previous in (None, 0) else 100 * (count - previous) / previous
    return {"count": count, "previous_count": previous,
            "change": None if previous is None else count - previous,
            "pct_change": pct, "status": status}


WEEKS = {
    "2026-W50": {"prix": change(10, None, "initial")},
    "2026-W51": {
        "prix": change(8, 10, "baisse"),        # -20 %
        "cloud": change(13, 10, "hausse"),      # +30 %
        "ia": change(105, 100, "stable"),       # +5 %
        "promo": change(3, 0, "nouveau"),
    },
}


def test_seules_les_variations_au_dela_du_seuil_alertent():
    alerts = evaluate_alerts(WEEKS, AlertRules(threshold_pct=10))
    assert {(a.keyword, a.level) for a in alerts} == {
        ("prix", "baisse"), ("cloud", "variation"), ("promo", "opportunite")}


def test_alertes_de_la_derniere_semaine_seulement():
    assert {a.week for a in evaluate_alerts(WEEKS)} == {"2026-W51"}


def test_ordre_baisse_puis_variation_puis_opportunite():
    assert [a.level for a in evaluate_alerts(WEEKS)] == ["baisse", "variation", "opportunite"]


def test_seuil_egal_a_la_variation_declenche():
    alerts = evaluate_alerts(WEEKS, AlertRules(threshold_pct=20))
    assert ("prix", "baisse") in {(a.keyword, a.level) for a in alerts}


def test_niveaux_desactives():
    alerts = evaluate_alerts(WEEKS, AlertRules(enabled_levels=("opportunite",)))
    assert [a.keyword for a in alerts] == ["promo"]


def test_nouveaute_sous_le_minimum_ignoree():
    assert evaluate_alerts(WEEKS, AlertRules(min_count=5, enabled_levels=("opportunite",))) == []


def test_message_lisible():
    alert = next(a for a in evaluate_alerts(WEEKS) if a.keyword == "prix")
    assert alert.message == "« prix » : 10 → 8 mention(s) (-20 %)."
    assert alert.label == "Baisse"


def test_sans_donnees():
    assert evaluate_alerts({}) == []


@pytest.mark.parametrize("kwargs", [{"threshold_pct": -1}, {"enabled_levels": ("inconnu",)}])
def test_regles_invalides(kwargs):
    with pytest.raises(ValueError):
        AlertRules(**kwargs)


def test_semaine_choisie_plutot_que_la_derniere():
    weeks = {**WEEKS, "2026-W52": {"prix": change(1, 8, "baisse")}}
    alerts = evaluate_alerts(weeks, week="2026-W51")
    assert {a.week for a in alerts} == {"2026-W51"}
    assert evaluate_alerts(weeks, week="2026-W40") == []
