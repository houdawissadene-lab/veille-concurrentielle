"""Tests des rapports PDF et exports CSV (src/presentation/reports.py)."""
import csv
import io
from datetime import date

from src.intelligence.demo_data import make_demo_bundles
from src.intelligence.report import analyze_processed_bundles
from src.presentation.reports import build_pdf, documents_to_csv, filter_documents, report_filename

DOCS = [
    {"title": "Offre fibre", "source": "Flux A", "url": "https://example.org/1",
     "published": "2026-12-14T08:00:00", "keywords": ["fibre", "prix"], "content": "Texte, avec virgule"},
    {"title": "Nouveau cloud", "source": "Flux B", "url": "https://example.org/2",
     "published": "2026-11-30T08:00:00", "keywords": ["cloud"], "content": "Texte"},
    {"title": "Sans date", "source": "Flux A", "url": "https://example.org/3",
     "published": "", "keywords": ["prix"], "content": "Texte"},
]


def test_nom_de_fichier_normalise():
    assert report_filename("Électronique Maroc", date(2026, 12, 21)) == "rapport_electronique_maroc_20261221.pdf"
    assert report_filename("Offres d'emploi / data", date(2026, 1, 5)) == "rapport_offres_d_emploi_data_20260105.pdf"
    assert report_filename("???", date(2026, 1, 5)) == "rapport_projet_20260105.pdf"


def test_filtre_par_source_mot_cle_et_date():
    assert [d["url"] for d in filter_documents(DOCS, source="Flux A")] == ["https://example.org/1", "https://example.org/3"]
    assert [d["title"] for d in filter_documents(DOCS, keyword="PRIX")] == ["Offre fibre", "Sans date"]
    assert [d["title"] for d in filter_documents(DOCS, since="2026-12-01")] == ["Offre fibre"]
    assert len(filter_documents(DOCS)) == 3


def test_csv_colonnes_et_mots_cles():
    rows = list(csv.DictReader(io.StringIO(documents_to_csv(DOCS))))
    assert list(rows[0]) == ["title", "source", "url", "published", "keywords", "content"]
    assert rows[0]["keywords"] == "fibre, prix"
    assert rows[0]["content"] == "Texte, avec virgule"


def test_pdf_avec_donnees_demo():
    dashboard = {"source": "demo", "document_count": 16, "latest_publication": "2026-12-14",
                 **analyze_processed_bundles(make_demo_bundles())}
    alerts = [{"label": "Baisse", "keyword": "cloud", "week": "2026-W51",
               "message": "« cloud » : 2 → 1 mention(s) (-50 %)."}]
    pdf = build_pdf("Électronique Maroc", dashboard, alerts)
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 2000


def test_pdf_sans_donnees():
    assert build_pdf("Vide", {"document_count": 0}, []).startswith(b"%PDF")


def _changes(weeks, kw_counts):
    return {w: {kw: {"count": counts[i], "previous_count": None, "change": None,
                     "pct_change": None, "status": "stable"} for kw, counts in kw_counts.items()}
            for i, w in enumerate(weeks)}


def test_pdf_graphique_beaucoup_de_semaines_et_zeros():
    weeks = [f"2026-W{n:02d}" for n in range(6, 53)]
    changes = _changes(weeks, {"adidas": [n % 7 for n in range(len(weeks))],
                               "samba": [0] * len(weeks)})
    dashboard = {"source": "stockage", "document_count": 40, "reference_week": "2026-W51",
                 "weekly_keyword_changes": changes}
    assert build_pdf("Test", dashboard, []).startswith(b"%PDF")


def test_pdf_graphique_une_seule_semaine():
    dashboard = {"document_count": 1, "reference_week": "2026-W51",
                 "weekly_keyword_changes": _changes(["2026-W51"], {"cloud": [1]})}
    assert build_pdf("Test", dashboard, []).startswith(b"%PDF")


def test_pdf_prix_en_plusieurs_devises_sans_graphique_de_prix():
    profile = lambda name, cur: {"competitor": name, "document_count": 2, "topics": {},  # noqa: E731
                                 "price_stats_by_currency": {cur: {"count": 1, "min": 1, "max": 2, "average": 1.5}}}
    dashboard = {"document_count": 4, "competitors": {"competitors": [profile("A", "MAD"), profile("B", "EUR")]}}
    assert build_pdf("Test", dashboard, []).startswith(b"%PDF")


def test_titre_en_arabe_signale_dans_le_pdf():
    from src.presentation.reports import _latin1
    assert _latin1("Titre : السيارات الكهربائية بالمغرب - Hespress") == "Titre : [texte en arabe] - Hespress"


def test_titre_en_arabe_ecrit_dans_le_pdf():
    from pypdf import PdfReader
    from src.presentation.reports import _Report
    pdf = _Report("Projet")
    pdf.add_page()
    pdf.para("- سيارات (Hespress, 23/12/2026) [1]")
    text = PdfReader(io.BytesIO(bytes(pdf.output()))).pages[0].extract_text()
    assert "[texte en arabe]" not in text and "?" not in text
    assert "Hespress, 23/12/2026) [1]" in text


def test_pdf_sans_uharfbuzz_garde_les_polices_de_base(monkeypatch):
    from fpdf.errors import FPDFException
    from src.presentation.reports import _Report

    def absent(*args, **kwargs):
        raise FPDFException("uharfbuzz")
    monkeypatch.setattr(_Report, "set_text_shaping", absent)
    pdf = _Report("Projet")
    pdf.add_page()
    pdf.para("سيارات « test »")
    assert pdf.clean("سيارات") == "[texte en arabe]" and bytes(pdf.output()).startswith(b"%PDF")
