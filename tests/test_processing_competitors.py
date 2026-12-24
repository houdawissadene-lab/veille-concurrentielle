from src.processing.competitors import detect_competitors


def test_mot_entier_sans_tenir_compte_de_la_casse():
    assert detect_competitors("Les baskets NIKE", "", ["Nike"]) == ["Nike"]
    assert detect_competitors("Une pumatique", "", ["Puma"]) == []


def test_tous_les_concurrents_du_plus_cite_au_moins_cite():
    names = ["Nike", "Puma", "Asics"]
    assert detect_competitors("Puma lance un modèle", "Nike réagit, dit Nike", names) == ["Puma", "Nike"]


def test_egalite_doublons_et_aucun_concurrent():
    assert detect_competitors("Nike contre Puma", "", ["Puma", "Nike"]) == ["Puma", "Nike"]
    assert detect_competitors("Nike", "", ["Nike", "nike"]) == ["Nike"]
    assert detect_competitors("Rien", "du tout", ["Puma", " "]) == []
