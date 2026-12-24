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
from pathlib import Path
from typing import Any, Iterable

from fpdf import FPDF
from fpdf.errors import FPDFException

# Classements techniques du traitement, sans intérêt pour un lecteur.
TECHNICAL_TOPICS = ("Matched Keywords", "Uncategorized")

logger = logging.getLogger(__name__)

CSV_FIELDS = ["title", "source", "url", "published", "keywords", "content"]

# Liberation Sans pour le latin, DejaVu Sans pour l'arabe.
FONTS_DIR = Path(__file__).parent / "polices"
FONT_FILES = {"": "LiberationSans-Regular.ttf", "B": "LiberationSans-Bold.ttf", "I": "LiberationSans-Italic.ttf"}

# Sans ces polices, il reste celles de fpdf2, en latin-1 : on remplace les caractères hors table.
_REPLACEMENTS = {"« ": "\"", " »": "\"", "—": "-", "–": "-", "’": "'", "‘": "'", "“": '"', "”": '"', "…": "...",
                 "→": "->", "«": '"', "»": '"', "\u00a0": " ", "\u202f": " "}


_ARABIC = re.compile(r"[\u0600-\u06ff](?:[^a-zA-ZÀ-ÿ\n]*[\u0600-\u06ff])*")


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
    # Les polices intégrées n'ont pas l'arabe : mieux vaut le dire qu'écrire « ???? ».
    text = _ARABIC.sub("[texte en arabe]", str(text))
    for src, dst in _REPLACEMENTS.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", "replace").decode("latin-1")


# Couleurs + motifs de trait : les séries restent lisibles imprimées en noir et blanc.
_SERIES = [((91, 63, 214), (0, 0)), ((194, 65, 12), (2.0, 1.2)), ((15, 118, 110), (0.6, 0.8)),
           ((31, 27, 46), (3.0, 1.0)), ((180, 83, 9), (1.2, 0.6))]
_GRID = (226, 223, 232)
_INK = (94, 88, 112)


def _nice_max(value: float) -> float:
    """Borne haute « ronde » de l'axe vertical (1, 2, 5 × 10^n)."""
    if value <= 0:
        return 1
    magnitude = 10 ** (len(str(int(value))) - 1)
    for step in (1, 2, 5, 10):
        if value <= step * magnitude:
            return step * magnitude
    return 10 * magnitude


def _fmt(value: float) -> str:
    return f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}"


class _Charts:
    """Graphiques vectoriels dessinés directement avec fpdf2 (pas de dépendance en plus)."""

    def _reserve(self, height: float):
        if self.get_y() + height > self.page_break_trigger:
            self.add_page()

    def line_chart(self, labels: list[str], series: dict[str, list[float]], height: float = 62,
                   y_title: str = ""):
        """Une courbe par série, axe vertical à partir de 0, légende sous le graphique."""
        if not labels or not series:
            return
        self._reserve(height + 16)
        left, top = self.l_margin + 10, self.get_y() + 8
        width = self.epw - 12
        ymax = _nice_max(max((v for vals in series.values() for v in vals), default=0))

        def x_at(i: int) -> float:
            return left + (width * i / (len(labels) - 1) if len(labels) > 1 else width / 2)

        def y_at(v: float) -> float:
            return top + height - height * v / ymax

        self.set_font("Helvetica", "", 7)
        self.set_text_color(*_INK)
        self.set_line_width(0.2)
        for frac in (0, 0.5, 1):
            y = y_at(ymax * frac)
            self.set_draw_color(*_GRID)
            self.line(left, y, left + width, y)
            self.set_xy(self.l_margin, y - 2)
            self.cell(9, 4, _fmt(ymax * frac), align="R")
        if y_title:
            self.set_xy(self.l_margin, top - 5)
            self.cell(0, 4, self.clean(y_title))

        step = max(1, -(-len(labels) // 8))  # au plus ~8 étiquettes lisibles
        for i, label in enumerate(labels):
            last_i = len(labels) - 1
            if i == last_i or (i % step == 0 and last_i - i >= step * 0.7):
                self.set_xy(x_at(i) - 10, top + height + 1)
                self.cell(20, 4, self.clean(label), align="C")

        for idx, (name, values) in enumerate(series.items()):
            color, dash = _SERIES[idx % len(_SERIES)]
            self.set_draw_color(*color)
            self.set_fill_color(*color)
            self.set_line_width(0.6)
            self.set_dash_pattern(dash=dash[0], gap=dash[1])
            points = [(x_at(i), y_at(v)) for i, v in enumerate(values)]
            if len(points) > 1:
                self.polyline(points)
            self.set_dash_pattern()
            for x, y in points:
                self.circle(x, y, 0.7, style="F")

        legend_y = top + height + 7
        x = left
        self.set_font("Helvetica", "", 8)
        for idx, name in enumerate(series):
            color, dash = _SERIES[idx % len(_SERIES)]
            self.set_draw_color(*color)
            self.set_line_width(0.6)
            self.set_dash_pattern(dash=dash[0], gap=dash[1])
            self.line(x, legend_y + 2, x + 8, legend_y + 2)
            self.set_dash_pattern()
            self.set_xy(x + 9, legend_y)
            label = self.clean(name)
            self.cell(self.get_string_width(label) + 2, 4, label)
            x += self.get_string_width(label) + 16
        self.set_line_width(0.2)
        self.set_draw_color(0, 0, 0)
        self.set_text_color(31, 27, 46)
        self.set_xy(self.l_margin, legend_y + 7)

    def bar_chart(self, items: list[tuple[str, float]], unit: str = "", title: str = ""):
        """Barres horizontales triées, valeur écrite au bout de chaque barre."""
        if not items:
            return
        bar_h, gap = 5, 2.5
        self._reserve(len(items) * (bar_h + gap) + 10)
        if title:
            self.para(title, 9, "B")
        label_w = 35
        left = self.l_margin + label_w
        width = self.epw - label_w - 25
        vmax = max(v for _, v in items) or 1
        y = self.get_y() + 1
        self.set_font("Helvetica", "", 8)
        for label, value in sorted(items, key=lambda kv: -kv[1]):
            self.set_text_color(31, 27, 46)
            self.set_xy(self.l_margin, y)
            self.cell(label_w - 2, bar_h, self.clean(label), align="R")
            self.set_fill_color(*_SERIES[0][0])
            self.rect(left, y, max(width * value / vmax, 0.5), bar_h, style="F")
            self.set_xy(left + width * value / vmax + 1.5, y)
            self.set_text_color(*_INK)
            self.cell(22, bar_h, self.clean(f"{_fmt(value)} {unit}".strip()))
            y += bar_h + gap
        self.set_text_color(31, 27, 46)
        self.set_xy(self.l_margin, y + 2)


class _Report(_Charts, FPDF):
    def __init__(self, project: str):
        super().__init__(format="A4")
        self.project = project
        self.set_auto_page_break(auto=True, margin=15)
        self.set_margins(15, 15, 15)
        self.known_characters = self._load_fonts()

    def _load_fonts(self) -> set[int]:
        """Charge les polices qui écrivent l'arabe ; renvoie les caractères connus, ou rien si c'est impossible."""
        try:
            self.set_text_shaping(True)  # lie les lettres arabes et les écrit de droite à gauche
        except FPDFException:
            logger.warning("Module uharfbuzz absent : l'arabe ne sera pas écrit dans le PDF")
            return set()
        for style, file in FONT_FILES.items():
            self.add_font("Liberation", style, FONTS_DIR / file)
        self.add_font("DejaVu", "", FONTS_DIR / "DejaVuSans.ttf")
        self.set_fallback_fonts(["DejaVu"], exact_match=False)
        return {code for font in self.fonts.values() for code in font.cmap}

    def set_font(self, family=None, style="", size=0):
        super().set_font("Liberation" if family == "Helvetica" and self.known_characters else family, style, size)

    def clean(self, text: Any) -> str:
        """Texte que les polices chargées savent écrire."""
        if not self.known_characters:
            return _latin1(text)
        # Marque invisible « gauche à droite » : la ponctuation et les dates voisines restent à leur place.
        text = _ARABIC.sub("\u200e\\g<0>\u200e", str(text))
        return "".join(c if ord(c) in self.known_characters or c == "\n" else "?" for c in text)

    def header(self):
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(91, 63, 214)
        self.cell(0, 6, self.clean(f"Radar Marché - {self.project}"), new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(31, 27, 46)
        self.ln(2)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(94, 88, 112)
        self.cell(0, 6, f"Page {self.page_no()}", align="C")

    def h1(self, text: str):
        self.set_font("Helvetica", "B", 18)
        self.multi_cell(0, 9, self.clean(text), new_x="LMARGIN", new_y="NEXT")

    def h2(self, text: str):
        self.ln(4)
        self.set_font("Helvetica", "B", 13)
        self.multi_cell(0, 7, self.clean(text), new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def para(self, text: str, size: int = 10, style: str = ""):
        self.set_font("Helvetica", style, size)
        self.multi_cell(0, 5, self.clean(text), new_x="LMARGIN", new_y="NEXT")

    def table(self, headers: list[str], rows: list[list[Any]], widths: list[int]):
        self.set_font("Helvetica", "B", 9)
        self.set_fill_color(251, 250, 247)
        for h, w in zip(headers, widths):
            self.cell(w, 7, self.clean(h), border=1, fill=True)
        self.ln()
        self.set_font("Helvetica", "", 9)
        for row in rows:
            for value, w in zip(row, widths):
                text = self.clean(value)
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

        insights = dashboard.get("insights") or {}
        if insights.get("summary"):
            pdf.h2("En bref")
            for line in insights["summary"]:
                pdf.para(f"- {line}", 10)

        pdf.para("Articles cherchés avec le projet GDELT (https://www.gdeltproject.org/), Google News et des flux de médias.", 8, "I")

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
            shown = [w for w in weeks if w <= last]
            keywords = sorted(changes[last])
            pdf.para(f"Mentions par semaine jusqu'à {last}, dernière semaine terminée"
                     " (les semaines sans article valent 0).", 9)
            pdf.line_chart(shown, {kw: [changes[w].get(kw, {}).get("count", 0) for w in shown]
                                   for kw in keywords}, y_title="Mentions")
            pdf.para(f"Semaine {last} comparée à la précédente.", 9)
            pdf.table(["Mot-clé", "Mentions", "Semaine préc.", "Variation", "Statut"], rows,
                      [50, 30, 35, 35, 30])
        else:
            pdf.para("Évolution non disponible : il faut au moins une semaine terminée avec des documents datés.")

        pdf.h2("Concurrents")
        if competitors:
            themes = {d["competitor"]: list(d["themes"])
                      for d in (dashboard.get("insights") or {}).get("competitors", [])}
            rows = []
            for p in competitors:
                prices = " · ".join(f"{s['average']:.1f} {cur} ({s['min']:.0f}-{s['max']:.0f})"
                                    for cur, s in p.get("price_stats_by_currency", {}).items()) or "-"
                topics = [t for t in p.get("topics", {}) if t not in TECHNICAL_TOPICS]
                topics = ", ".join((topics or themes.get(p["competitor"], []))[:3]) or "-"
                rows.append([p["competitor"], p["document_count"], topics, prices])
            pdf.table(["Concurrent", "Documents", "Thèmes principaux", "Prix moyen (min-max)"], rows,
                      [35, 22, 70, 53])
            pdf.ln(3)
            pdf.bar_chart([(p["competitor"], p["document_count"]) for p in competitors],
                          "doc.", "Documents par concurrent")
            currencies = {cur for p in competitors for cur in p.get("price_stats_by_currency", {})}
            if len(currencies) == 1:
                cur = currencies.pop()
                pdf.bar_chart([(p["competitor"], round(p["price_stats_by_currency"][cur]["average"], 1))
                               for p in competitors if cur in p.get("price_stats_by_currency", {})],
                              cur, f"Prix moyen ({cur})")
        else:
            pdf.para("Aucun concurrent identifié dans les documents.")

        details = insights.get("competitors") or []
        if details:
            pdf.h2("Part de mentions et ton des titres")
            pdf.table(["Concurrent", "Articles", "Part", "Positifs", "Négatifs", "Sans ton repéré"],
                      [[d["competitor"], d["documents"], f"{d['share_pct']:.0f} %", d["tone"]["positif"],
                        d["tone"]["negatif"], d["tone"]["indetermine"]] for d in details],
                      [50, 25, 20, 25, 25, 35])
        if insights.get("themes"):
            pdf.h2("Thèmes des articles")
            names = [d["competitor"] for d in details[:4]]
            pdf.table(["Thème", "Articles", *names],
                      [[t["theme"], t["count"], *(t["by_competitor"].get(n, 0) for n in names)]
                       for t in insights["themes"]],
                      [60, 24, *([24] * len(names))])
        if insights.get("highlights"):
            pdf.h2("Articles à lire en premier")
            for h in insights["highlights"]:
                pdf.para(f"- {h['title']} ({h['publisher']}, {(h['published'] or '-')[:10]})", 9)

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
                    pdf.para(f"- {f['statement']} (sources : {refs})", 9)

        data = bytes(pdf.output())
        logger.info("Rapport PDF généré pour %s (%d octets)", project, len(data))
        return data
    except Exception:
        logger.exception("Échec de génération du rapport PDF pour %s", project)
        raise
