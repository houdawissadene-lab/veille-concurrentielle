"""Rapport PDF de synthèse et export CSV.

Aucune donnée personnelle : seuls les titres, sources, URL publiques et
mots-clés des documents sont exportés.
"""
import csv
import io
import logging
import re
import unicodedata
from datetime import date, datetime
from typing import Any, Iterable

from fpdf import FPDF

logger = logging.getLogger(__name__)

CSV_FIELDS = ["title", "source", "url", "published", "keywords", "content"]

# Les polices intégrées de fpdf2 sont en latin-1 : on remplace les caractères hors table.
_REPLACEMENTS = {"« ": "\"", " »": "\"", "—": "-", "–": "-", "’": "'", "‘": "'", "“": '"', "”": '"', "…": "...",
                 "→": "->", "«": '"', "»": '"', "\u00a0": " ", "\u202f": " "}


def report_filename(project: str, day: date | None = None) -> str:
    """rapport_<projet>_<AAAAMMJJ>.pdf, projet sans accents ni espaces."""
    day = day or date.today()
    ascii_name = unicodedata.normalize("NFKD", project).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_name.lower()).strip("_") or "projet"
    return f"rapport_{slug}_{day.strftime('%Y%m%d')}.pdf"


def filter_documents(documents: Iterable[dict[str, Any]], source: str | None = None,
                     keyword: str | None = None, since: str | None = None) -> list[dict[str, Any]]:
    """Filtre les documents par source, mot-clé et date de publication (ISO, inclusive)."""
    result = []
    for d in documents:
        if source and d.get("source") != source:
            continue
        if keyword and keyword.lower() not in [k.lower() for k in d.get("keywords", [])]:
            continue
        if since and (not d.get("published") or str(d["published"])[:10] < since[:10]):
            continue
        result.append(d)
    return result


def documents_to_csv(documents: Iterable[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for d in documents:
        writer.writerow({**{f: d.get(f, "") for f in CSV_FIELDS},
                         "keywords": ", ".join(d.get("keywords", []))})
    return buf.getvalue()


def _latin1(text: Any) -> str:
    text = str(text)
    for src, dst in _REPLACEMENTS.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", "replace").decode("latin-1")


class _Report(FPDF):
    def __init__(self, project: str):
        super().__init__(format="A4")
        self.project = project
        self.set_auto_page_break(auto=True, margin=15)
        self.set_margins(15, 15, 15)

    def header(self):
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(91, 63, 214)
        self.cell(0, 6, _latin1(f"Radar Marché - {self.project}"), new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(31, 27, 46)
        self.ln(2)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(94, 88, 112)
        self.cell(0, 6, f"Page {self.page_no()}", align="C")

    def h1(self, text: str):
        self.set_font("Helvetica", "B", 18)
        self.multi_cell(0, 9, _latin1(text), new_x="LMARGIN", new_y="NEXT")

    def h2(self, text: str):
        self.ln(4)
        self.set_font("Helvetica", "B", 13)
        self.multi_cell(0, 7, _latin1(text), new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def para(self, text: str, size: int = 10, style: str = ""):
        self.set_font("Helvetica", style, size)
        self.multi_cell(0, 5, _latin1(text), new_x="LMARGIN", new_y="NEXT")

    def table(self, headers: list[str], rows: list[list[Any]], widths: list[int]):
        self.set_font("Helvetica", "B", 9)
        self.set_fill_color(251, 250, 247)
        for h, w in zip(headers, widths):
            self.cell(w, 7, _latin1(h), border=1, fill=True)
        self.ln()
        self.set_font("Helvetica", "", 9)
        for row in rows:
            for value, w in zip(row, widths):
                text = _latin1(value)
                while text and self.get_string_width(text) > w - 2:
                    text = text[:-4] + "..."
                self.cell(w, 6, text, border=1)
            self.ln()


def build_pdf(project: str, dashboard: dict[str, Any], alerts: list[dict[str, Any]],
              generated_at: datetime | None = None) -> bytes:
    """Rapport de synthèse : indicateurs, tendances, concurrents, SWOT et alertes."""
    try:
        generated_at = generated_at or datetime.now()
        pdf = _Report(project)
        pdf.add_page()
        pdf.h1("Rapport de veille concurrentielle")
        source = "données fictives (démo)" if dashboard.get("source") == "demo" else "données collectées"
        pdf.para(f"Projet : {project} · Généré le {generated_at.strftime('%d/%m/%Y à %H:%M')} · Source : {source}",
                 9)

        changes = dashboard.get("weekly_keyword_changes") or {}
        weeks = sorted(changes)
        competitors = (dashboard.get("competitors") or {}).get("competitors", [])

        pdf.h2("Indicateurs")
        pdf.table(["Documents", "Concurrents", "Semaines", "Alertes", "Dernière publication"],
                  [[dashboard.get("document_count", 0), len(competitors), len(weeks), len(alerts),
                    (dashboard.get("latest_publication") or "-")[:10]]],
                  [30, 30, 30, 30, 60])

        pdf.h2("Alertes de la période")
        if alerts:
            pdf.table(["Niveau", "Mot-clé", "Semaine", "Détail"],
                      [[a["label"], a["keyword"], a["week"], a["message"]] for a in alerts],
                      [35, 30, 25, 90])
        else:
            pdf.para("Aucune alerte avec les règles actuelles.")

        pdf.h2("Tendances des mots-clés")
        last = dashboard.get("reference_week") or (weeks[-1] if weeks else None)
        if last in changes:
            rows = []
            for kw, c in sorted(changes[last].items(), key=lambda kv: -kv[1]["count"]):
                pct = c.get("pct_change")
                rows.append([kw, c["count"], c.get("previous_count") if c.get("previous_count") is not None else "-",
                             "-" if pct is None else f"{pct:+.0f} %", c.get("status", "")])
            pdf.para(f"Semaine {last} comparée à la précédente.", 9)
            pdf.table(["Mot-clé", "Mentions", "Semaine préc.", "Variation", "Statut"], rows,
                      [50, 30, 35, 35, 30])
        else:
            pdf.para("Évolution non disponible : il faut au moins une semaine terminée avec des documents datés.")

        pdf.h2("Concurrents")
        if competitors:
            rows = []
            for p in competitors:
                prices = " · ".join(f"{s['average']:.1f} {cur} ({s['min']:.0f}-{s['max']:.0f})"
                                    for cur, s in p.get("price_stats_by_currency", {}).items()) or "-"
                topics = ", ".join(list(p.get("topics", {}))[:3])
                rows.append([p["competitor"], p["document_count"], topics, prices])
            pdf.table(["Concurrent", "Documents", "Thèmes principaux", "Prix moyen (min-max)"], rows,
                      [35, 22, 70, 53])
        else:
            pdf.para("Aucun concurrent identifié dans les documents.")

        labels = [("strengths", "Forces"), ("weaknesses", "Faiblesses"),
                  ("opportunities", "Opportunités"), ("threats", "Menaces")]
        for name, result in (dashboard.get("swot_by_competitor") or {}).items():
            pdf.h2(f"SWOT - {name}")
            pdf.para("Propositions automatiques, à relire avant toute décision.", 8, "I")
            for key, label in labels:
                findings = result.get("swot", {}).get(key, [])
                pdf.para(f"{label} ({len(findings)})", 10, "B")
                if not findings:
                    pdf.para("Preuves insuffisantes.", 9)
                for f in findings:
                    refs = "; ".join(result.get("sources", {}).get(i, {}).get("title", i)
                                     for i in f.get("source_ids", []))
                    pdf.para(f"- {f['statement']} (source : {refs})", 9)

        data = bytes(pdf.output())
        logger.info("Rapport PDF généré pour %s (%d octets)", project, len(data))
        return data
    except Exception:
        logger.exception("Échec de génération du rapport PDF pour %s", project)
        raise
