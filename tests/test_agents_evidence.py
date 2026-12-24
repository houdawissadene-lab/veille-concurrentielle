"""Contrôle des phrases du modèle contre leurs sources."""
import pytest

from src.agents.evidence import Evidence, numbers, problem


def fact(text, id="F1", subject="France"):
    return Evidence(id=id, kind="fait", text=text, url="https://example.org", ref=id, subject=subject)


SALES = fact("France, Ventes de café en grains : 1 916 tonnes, période janvier-novembre 2026")
GROWTH = fact("France, Croissance des ventes : 13,4 %, période 2025")


@pytest.mark.parametrize("statement, source", [
    ("De janvier à novembre 2026, 1916 tonnes de café en grains ont été vendues en France.", SALES),
    ("En 2025, les ventes ont progressé de 13,4 % en France.", GROWTH),
    ("La Moka Plus pèse 2,5 kg.", fact("Moka Plus, Poids : 2.5 kg", subject="Moka Plus")),
])
def test_faithful_sentences_pass(statement, source):
    assert problem(statement, [source]) == ""


@pytest.mark.parametrize("statement, source, reason", [
    ("Les ventes de café en grains atteignent 2 916 tonnes en France.", SALES, "chiffre"),
    ("En 2025, la croissance des ventes est de 13,4 millions en France.", GROWTH, "chiffre"),
    ("En 2025, la croissance des ventes est de 13,4 en France.", GROWTH, "chiffre"),
    ("Les ventes de café en grains de Lavazza sont de 1 916 tonnes en France.", SALES, "nom absent"),
    ("Les ventes de café en grains sont en hausse en France.", SALES, "hausse"),
    ("En 2025, les ventes ont reculé de 13,4 % en France.", GROWTH, "baisse"),
    ("La France est le leader des ventes de café en grains.", SALES, "jugement"),
    ("Les ventes de café en grains ne sont pas de 1 916 tonnes.", SALES, "négation"),
    ("Les consommateurs apprécient surtout la qualité et la fraîcheur du produit.", SALES, "sens trop éloigné"),
])
def test_invented_or_twisted_sentences_are_refused(statement, source, reason):
    assert reason in problem(statement, [source])


def test_a_forgotten_negation_is_refused():
    source = fact("Zeta, Distribution : aucun magasin ouvert au Maroc", subject="Zeta")
    assert "négation" in problem("Zeta a un magasin ouvert au Maroc.", [source])


def test_no_source_no_sentence():
    assert problem("Le marché progresse.", []) == "aucune source réelle citée"


def test_article_titles_are_quoted_word_for_word():
    title = Evidence(id="A1", kind="article", text="Zeta ouvre une usine (Le Journal, 02/03/2026)", url="u", ref="u",
                     quote="Le Journal, 02/03/2026 : « Zeta ouvre une usine »")
    assert problem(title.quote, [title]) == ""
    assert "reformulé" in problem("Zeta va ouvrir une usine.", [title])


def test_swapped_figures_between_two_sources_are_refused():
    a = fact("Alpha, Ventes : 100 tonnes, période 2026", "F1", "Alpha")
    b = fact("Beta, Ventes : 200 tonnes, période 2026", "F2", "Beta")
    assert problem("En 2026, Alpha a des ventes de 100 tonnes et Beta de 200 tonnes.", [a, b]) == ""
    assert "mauvais sujet" in problem("En 2026, Alpha a des ventes de 200 tonnes et Beta de 100 tonnes.", [a, b])


@pytest.mark.parametrize("text, expected", [
    ("1 916 et 1\u202f916,5", {"1916", "1916.5"}), ("228.060 voitures", {"228060"}), ("13,4 % et 13 milliards", {"13.4 %", "13 milliard"}),
    ("0,125 kg", {"0.125"}), ("en 2026 100 magasins", {"2026", "100"})])
def test_numbers_have_one_common_form(text, expected):
    assert numbers(text) == expected
