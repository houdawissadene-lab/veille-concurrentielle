from src.processing.competitors import detect_competitor


def test_mot_entier_sans_tenir_compte_de_la_casse():
    assert detect_competitor("Les baskets NIKE", "", ["Nike"]) == "Nike"
    assert detect_competitor("Une pumatique", "", ["Puma"]) is None


def test_le_titre_compte_plus_que_le_texte():
    assert detect_competitor("Puma lance un modèle", "Nike réagit, dit Nike", ["Nike", "Puma"]) == "Puma"


def test_egalite_et_aucun_concurrent():
    assert detect_competitor("Nike contre Puma", "", ["Puma", "Nike"]) == "Puma"
    assert detect_competitor("Rien", "du tout", ["Puma", " "]) is None
    assert detect_competitor("Nike", "", []) is None
