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
