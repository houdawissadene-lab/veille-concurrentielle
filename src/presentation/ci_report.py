"""Rapport de veille en 10 parties, avec une citation numérotée pour chaque constat.

`build_report` prépare le contenu (affiché par le site) ; `report_pdf` le met en page.
Une donnée absente est signalée comme telle : rien n'est inventé pour remplir une partie.
"""
import re
import statistics
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

from fpdf import FPDF
from fpdf.fonts import FontFace

from src.agents.evidence import Evidence, problem
from src.intelligence.facts import CONFIDENCES
from src.intelligence.opportunities import fact_ref, ranking, scenario_volumes
from src.presentation.report_settings import Feature, ReportSettings
from src.presentation.reports import _Report
from src.sources.strategy import SearchDomain

MAX_ARTICLES = 6
MAX_EVIDENCE_FACTS = 10  # par partie, pour rester dans la mémoire d'un petit modèle
MAX_KEY_FACTS = 6
MAX_FEATURES = 4
# Préoccupations communes à tous les marchés, cherchées dans les titres (français, anglais, arabe).
# Celles d'un marché précis viennent des réglages du projet.
CONCERNS = {
    "Prix et coût": r"\bprix\b|\bcoûts?\b|\bcher|\btarif|\bprices?\b|\bcosts?\b|أسعار|سعر|ثمن",
    "Taxes et règles": r"\btaxe|\btva\b|\bdouan|\bréglement|\btariffs?\b|\bdut(?:y|ies)\b|رسوم|قانون",
    "Sécurité et défauts": r"\bincendie|\bpanne|\brappel de|\brecall|\bfires?\b|\bsécurité|حريق",
}


class _Sources:
    """Registre des sources : un numéro par adresse, dans l'ordre d'apparition."""

    def __init__(self):
        self.rows: dict[str, dict[str, Any]] = {}

    def cite(self, url: str, name: str, published: str | None, collected: str | None, kind: str) -> str:
        row = self.rows.setdefault(url, {"number": len(self.rows) + 1, "url": url, "name": name,
                                         "published": (published or "")[:10], "collected": (collected or "")[:10],
                                         "kind": kind})
        return f"[{row['number']}]"

    def fact(self, fact: dict[str, Any]) -> str:
        return self.cite(fact["source_url"], fact["source_name"], fact["source_date"], fact["collected_on"], "Fait saisi")

    def facts(self, facts: list[dict[str, Any]]) -> str:
        return "".join(dict.fromkeys(self.fact(f) for f in facts))

    def article(self, doc: dict[str, Any]) -> str:
        return self.cite(doc["source_url"] or "", _headline(doc)[1], doc["published_at"], doc["collected_at"],
                         "Article collecté")


def _headline(doc: dict[str, Any]) -> tuple[str, str]:
    """(titre, média) : ces recherches écrivent « Titre - Média »."""
    if doc["source_name"].startswith(("Google News", "GDELT")) and " - " in doc["title"]:
        title, _, media = doc["title"].rpartition(" - ")
        return title, media
    return doc["title"], doc["source_name"]


def _p(text: str) -> dict:
    return {"type": "text", "text": text}


def _missing(text: str) -> dict:
    return {"type": "missing", "text": text}


def _list(items: list[str]) -> dict:
    return {"type": "list", "items": items}


def _table(headers: list[str], rows: list[list[Any]], widths: list[int]) -> dict:
    """`widths` : largeurs relatives des colonnes. Une cellule {text, url} est un lien."""
    return {"type": "table", "headers": headers, "rows": rows, "widths": widths}


def _bars(title: str, unit: str, items: list[tuple[str, float]]) -> dict:
    return {"type": "bars", "title": title, "unit": unit, "items": [list(i) for i in items]}


def _number(value: float) -> str:
    return f"{value:,.2f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")


def _value(fact: dict[str, Any]) -> str:
    return f"{_number(float(fact['value']))} {fact['unit']}" if fact["unit"] else fact["value"]


def _confidence(fact: dict[str, Any]) -> str:
    return CONFIDENCES[fact["confidence"]] + ("" if fact["verified"] else ", à relire")


def _day(value: str | None) -> str:
    return f"{value[8:10]}/{value[5:7]}/{value[:4]}" if value else "-"


class _Builder:
    def __init__(self, project, facts, analysis, dashboard, bundles, generated_at):
        self.project, self.facts, self.analysis = project, facts, analysis or {}
        self.dashboard, self.generated_at = dashboard, generated_at
        self.docs = sorted((b["document_record"] for b in bundles if b["document_record"]["source_url"]),
                           key=lambda d: d["published_at"] or "", reverse=True)
        self.sources = _Sources()
        self.by_ref = {fact_ref(f): f for f in facts}
        self.ranked = ranking(self.analysis)
        self.settings = ReportSettings(**project.get("report") or {})
        self.domains = [SearchDomain(**d) for d in project.get("domains", [])]
        self.features = self._features()
        self.models = self._models()
        self.currency = next(iter(Counter(m["facts"]["price"]["unit"] for m in self.models
                                          if "price" in m["facts"]).most_common(1)), ("",))[0]
        # Des prix en dirhams et en euros ne se comparent pas : seule la monnaie principale entre dans les calculs.
        self.priced = [m for m in self.models if m["price"] is not None and m["facts"]["price"]["unit"] == self.currency]
        flagged = [f for f in facts if f.get("key_indicator")]
        self.key_facts = (flagged or [f for f in self.of("marche") if f["unit"]])[:MAX_KEY_FACTS]
        self.key_facts_chosen = bool(flagged)
        self.agent_evidence = self.evidence()

    # =============== aides ===============

    def of(self, *categories: str) -> list[dict]:
        return [f for f in self.facts if f["category"] in categories]

    def cited(self, refs: list[str]) -> str:
        """Citations des faits liés à un choix ; un fait supprimé depuis est signalé."""
        found = [self.by_ref[r] for r in refs if r in self.by_ref]
        lost = len(refs) - len(found)
        text = self.sources.facts(found)
        return (text + (f" ({lost} source(s) manquante(s))" if lost else "")) or "sans source"

    def facts_table(self, facts: list[dict]) -> dict:
        return _table(["Sujet", "Mesure", "Valeur", "Période", "Confiance", "Source"],
                      [[f["subject"], f["metric"], _value(f), f["period"] or "-", _confidence(f), self.sources.fact(f)]
                       for f in facts], [17, 27, 26, 15, 13, 7])

    def recent(self, section: str, limit: int = MAX_ARTICLES) -> list[dict] | None:
        """Articles récents des domaines liés à une partie, un par titre ; None si aucun domaine n'y mène."""
        names = {d.name for d in self.domains if d.report_section == section}
        # Sans domaine, tous les articles viennent des mots-clés du projet : ils décrivent le marché.
        everything = not self.domains and section == "marche"
        if not names and not everything:
            return None
        seen, found = set(), []
        for doc in self.docs:
            if doc.get("source_type") == "arxiv":  # listées à part
                continue
            title = _headline(doc)[0]
            if (everything or names & set(doc.get("domains", []))) and title.casefold() not in seen:
                seen.add(title.casefold())
                found.append(doc)
            if len(found) == limit:
                break
        return found

    def articles(self, section: str) -> list[dict]:
        docs = self.recent(section)
        if docs is None:
            return [_missing("Aucune recherche par domaine n'alimente cette partie : ajoutez-en une dans Configurer.")]
        items = [f"{title} ({media}, {_day(doc['published_at'])}) {self.sources.article(doc)}"
                 for doc in docs for title, media in [_headline(doc)]]
        if not items:
            return [_missing("Aucun article collecté pour cette partie.")]
        return [_p("Articles récents trouvés par la collecte. Ce sont des titres à lire, pas des faits vérifiés :"),
                _list(items)]

    def _features(self) -> list[Feature]:
        """Caractéristiques choisies dans les réglages, sinon les plus fréquentes dans les faits du projet."""
        if self.settings.features:
            return self.settings.features
        found = Counter((f["metric"], f["unit"]) for f in self.of("modele")
                        if f["unit"] and not f["metric"].casefold().startswith(("prix", self.settings.sales_metric.casefold())))
        return [Feature(label=metric[:40], metric=metric[:80], unit=unit) for (metric, unit), _ in found.most_common(MAX_FEATURES)]

    def _models(self) -> list[dict[str, Any]]:
        """Une fiche par produit : son prix et ses caractéristiques. La clé d'une caractéristique est son rang."""
        models: dict[str, dict[str, Any]] = {}
        for f in self.of("modele"):
            metric = f["metric"].casefold()
            key = "price" if metric.startswith("prix") and f["unit"] else next(
                (i for i, x in enumerate(self.features) if f["unit"] and metric.startswith(x.metric.casefold())
                 and x.unit in ("", f["unit"])), None)
            if key is not None:
                model = models.setdefault(f["subject"], {"name": f["subject"], "segment": "", "facts": {}})
                model["segment"] = model["segment"] or f["segment"]
                model["facts"].setdefault(key, f)
        for m in models.values():
            price = m["facts"].get("price")
            m["price"] = float(price["value"]) if price else None
        return sorted(models.values(), key=lambda m: (m["price"] is None, m["price"] or 0))

    def comparable(self, model: dict, index: int) -> float | None:
        """Valeur d'une caractéristique, sauf si sa mesure est signalée comme non comparable (« urbaine »…)."""
        fact, word = model["facts"].get(index), self.features[index].not_comparable.casefold()
        return float(fact["value"]) if fact and not (word and word in fact["metric"].casefold()) else None

    def cell(self, model: dict, key: str | int) -> str:
        fact = model["facts"].get(key)
        if not fact:
            return "-"
        word = self.features[key].not_comparable if isinstance(key, int) else ""
        aside = f" ({word})" if word and word.casefold() in fact["metric"].casefold() else ""
        return f"{_value(fact)}{aside} {self.sources.fact(fact)}"

    # =============== agent de rapport ===============

    def evidence(self) -> dict[int, list[Evidence]]:
        """Preuves de chaque partie, montrées à l'agent puis utilisées pour contrôler ses phrases."""
        def fact(f: dict, kind: str = "fait") -> Evidence:
            text = f"{f['subject']}, {f['metric']} : {_value(f)}" + (f", période {f['period']}" if f["period"] else "")
            return Evidence(id="", kind=kind, text=text, url=f["source_url"], ref=f["id"], subject=f["subject"])

        def article(doc: dict) -> Evidence:
            title, media = _headline(doc)
            return Evidence(id="", kind="article", text=f"{title} ({media}, {_day(doc['published_at'])})",
                            url=doc["source_url"], ref=doc["source_url"],
                            quote=f"{media}, {_day(doc['published_at'])} : « {title} »")

        priority = {f["id"]: i for i, f in enumerate(self.key_facts)}
        def facts(*categories: str) -> list[Evidence]:
            chosen = sorted(self.of(*categories), key=lambda f: priority.get(f["id"], len(priority)))
            return [fact(f) for f in chosen[:MAX_EVIDENCE_FACTS]]

        def news(section: str) -> list[Evidence]:
            return [article(d) for d in self.recent(section) or [] if d["source_url"]]

        brands = [b.casefold() for b in self.project["competitors"]]
        rivals = [f for f in self.facts if f["category"] in ("marche", "modele") and f["subject"].casefold() in brands]
        judged = [Evidence(id="", kind="avis", ref=f"segment:{s['name']}", url="", subject=s["name"],
                           text=f"{s['name']}, note du groupe : {_number(s['total'])} sur 5, rang {i}. {s['reason']}")
                  for i, s in enumerate(self.ranked[:3], 1) if any(r in self.by_ref for r in s["facts"])]
        parts = {2: facts("marche") + news("marche"),
                 3: [fact(f) for f in rivals[:MAX_EVIDENCE_FACTS]] + news("concurrents"),
                 4: facts("modele"), 5: facts("technologie") + news("technologie"),
                 6: facts("client") + news("clients"), 7: facts("reglementation", "risque") + news("reglementation"),
                 9: judged}
        numbered = {}
        for part, items in parts.items():
            numbered[part] = [replace(e, id=f"{ {'fait': 'F', 'article': 'A', 'avis': 'G'}[e.kind] }{i}") for i, e in enumerate(items, 1)]
        return numbered

    def written(self, part: int) -> list[dict]:
        """Phrases de l'agent encore soutenues par leurs sources, contrôlées à chaque affichage du rapport."""
        draft = self.project.get("agent_report") or {}
        known = {e.ref: e for items in self.agent_evidence.values() for e in items}
        items = []
        for s in draft.get("statements", []):
            sources = [known[r] for r in s["refs"] if r in known]
            # Un fait corrigé ou supprimé depuis la rédaction fait disparaître la phrase.
            if s["part"] == part and len(sources) == len(s["refs"]) and not problem(s["text"], sources):
                items.append(f"{s['text']} {''.join(dict.fromkeys(self._cite_evidence(e) for e in sources))}")
        if not items:
            return []
        state = "relue par une personne" if draft.get("reviewed") else "à relire"
        return [{"type": "subtitle", "text": f"Synthèse de l'agent IA ({draft['model']}, {state})"}, _list(items)]

    def _cite_evidence(self, e: Evidence) -> str:
        if e.kind == "avis":
            segment = next(s for s in self.ranked if f"segment:{s['name']}" == e.ref)
            return self.cited(segment["facts"])
        if e.kind == "fait":
            return self.sources.fact(next(f for f in self.facts if f["id"] == e.ref))
        return self.sources.article(next(d for d in self.docs if d["source_url"] == e.ref))

    # =============== les 10 parties ===============

    def summary(self) -> list[dict]:
        blocks = []
        findings = [f"{f['metric']} ({', '.join(filter(None, (f['subject'], f['period'] or 'période non précisée')))}) : "
                    f"{_value(f)} {self.sources.fact(f)}" for f in self.key_facts]
        if self.priced:
            low = self.priced[0]
            findings.append(f"Produit le moins cher de la table : {low['name']}, {self.cell(low, 'price')}")
        if self.ranked:
            top = self.ranked[0]
            findings.append(f"Segment à servir en premier : {top['name']}, noté {_number(top['total'])} sur 5. "
                            f"{top['reason']} {self.cited(top['facts'])}")
        blocks.append(_list(findings) if findings else _missing("Aucun fait saisi : complétez la page Faits sourcés."))
        if decisions := self.analysis.get("decisions"):
            blocks += [{"type": "subtitle", "text": "Décisions à prendre"}, _list(decisions)]
        else:
            blocks.append(_missing("Aucune décision proposée : complétez la page Opportunités."))
        return blocks

    def market(self) -> list[dict]:
        facts = self.of("marche")
        blocks = [self.facts_table(facts)] if facts else [_missing("Aucun chiffre de marché saisi.")]
        # Même sujet, même unité et même période : des ventes de dix et de onze mois ne se comparent pas.
        groups = defaultdict(list)
        for f in facts:
            if f["metric"].startswith("Ventes ") and f["unit"]:
                groups[f["subject"], f["unit"], f["period"]].append(f)
        same = max(groups.values(), key=len, default=[])
        if len(same) > 1:
            title = ", ".join(filter(None, ("Ventes", same[0]["subject"], same[0]["period"])))
            blocks.append(_bars(f"{title} {self.sources.facts(same)}", same[0]["unit"],
                                sorted(((f["metric"].removeprefix("Ventes "), float(f["value"])) for f in same),
                                       key=lambda i: -i[1])))
        blocks += [_missing(line) for line in self.settings.missing_data]
        return blocks + self.articles("marche")

    def _of_brand(self, name: str, metric: str) -> dict | None:
        return next((f for f in self.facts if f["subject"].casefold() == name.casefold()
                     and f["metric"].casefold().startswith(metric.casefold())), None)

    def competitors(self) -> list[dict]:
        names = self.project["competitors"]
        if not names:
            return [_missing("Aucun concurrent choisi dans le projet.")]
        media = {c["competitor"]: c for c in self.dashboard["insights"]["competitors"]}
        middle = statistics.median(m["price"] for m in self.priced) if self.priced else None
        rows, empty = [], []
        for name in names:
            own = [m for m in self.models if re.match(rf"{re.escape(name)}(?!\w)", m["name"], re.IGNORECASE)]
            channel = self._of_brand(name, "Distribution")
            sales = self._of_brand(name, self.settings.sales_metric)
            if not own and not channel and not sales:
                empty.append(name)
                continue
            priced = [m for m in own if m in self.priced]
            position = "-"
            if priced:
                position = "Sous le prix médian" if priced[0]["price"] < middle else "Prix médian ou plus"
            row = [name, ", ".join(m["name"][len(name):].strip() or m["name"] for m in own) or "-",
                   f"dès {self.cell(priced[0], 'price')}" if priced else "-"]
            if self.features:
                best = max((m for m in own if 0 in m["facts"]), key=lambda m: float(m["facts"][0]["value"]), default=None)
                row.append(self.cell(best, 0) if best else "-")
            rows.append([*row, f"{_value(channel)} {self.sources.fact(channel)}" if channel else "-",
                         f"{_value(sales)} {self.sources.fact(sales)}" if sales else "-", position])
        blocks = []
        if rows:
            feature = [f"{self.features[0].label} (maximum)"] if self.features else []
            blocks.append(_table(["Marque", "Produits", "Prix", *feature, "Distribution",
                                  self.settings.sales_metric, "Position"], rows,
                                 [11, 17, 15, *([14] * len(feature)), 19, 14, 12]))
            if middle:
                blocks.append(_p(f"Position calculée : le produit le moins cher de la marque est comparé au prix médian "
                                 f"des produits de la table ({_number(middle)} {self.currency})."))
        if empty:
            blocks.append(_missing(f"Aucun fait saisi pour : {', '.join(empty)}."))
        shares = [(n, c["documents"]) for n, c in media.items()]
        if any(count for _, count in shares):
            blocks.append(_bars("Présence dans les articles collectés (visibilité dans la presse, pas les ventes)",
                                "articles", shares))
        return blocks + self.articles("concurrents")

    def products(self) -> list[dict]:
        if not self.models:
            return [_missing("Aucune fiche de produit : saisissez des prix et des caractéristiques dans Faits sourcés.")]
        groups = defaultdict(list)
        for m in self.models:
            groups[m["segment"] or "Segment non précisé"].append(m)
        ratios = [i for i, f in enumerate(self.features) if f.price_ratio]

        def ratio(m: dict, index: int) -> str:
            value = self.comparable(m, index)
            return _number(round(m["price"] / value, 2 if m["price"] / value < 100 else 0)) if m in self.priced and value else "-"

        headers = ["Produit", "Prix", *(f.label for f in self.features),
                   *(f"{self.currency} par {self.features[i].unit or self.features[i].label.lower()}" for i in ratios)]
        blocks = []
        for segment, models in groups.items():
            blocks += [{"type": "subtitle", "text": segment},
                       _table(headers, [[m["name"], self.cell(m, "price"), *(self.cell(m, i) for i in range(len(self.features))),
                                         *(ratio(m, i) for i in ratios)] for m in models],
                              [20, 18, *([17] * len(self.features)), *([10] * len(ratios))])]
        if self.priced:
            blocks.append(_bars("Prix par produit", self.currency, [(m["name"], m["price"]) for m in self.priced]))
        if unknown := [m["name"] for m in self.models if m["price"] is None]:
            blocks.append(_missing(f"Aucun prix saisi pour : {', '.join(unknown)}."))
        for i in ratios:
            f = self.features[i]
            aside = f" Les mesures « {f.not_comparable} » sont exclues : elles ne se comparent pas aux autres." if f.not_comparable else ""
            blocks.append(_p(f"{headers[2 + len(self.features) + ratios.index(i)]} : prix divisé par « {f.label} ».{aside}"))
        if others := [m["name"] for m in self.models if m["price"] is not None and m not in self.priced]:
            blocks.append(_p(f"Prix dans une autre monnaie que {self.currency}, donc non comparés : {', '.join(others)}."))
        notes = [f"{m['name']}, {f['metric'].lower()} : {f['note']} {self.sources.fact(f)}"
                 for m in self.models for f in m["facts"].values()
                 if any(w in f["note"].casefold() for w in ("à confirmer", "comparer", "correspond"))]
        if notes:
            blocks += [{"type": "subtitle", "text": "Points à vérifier avant de comparer"}, _list(notes)]
        return blocks

    def technology(self) -> list[dict]:
        themes = defaultdict(list)
        for f in self.of("technologie"):
            themes[f["segment"] or "Technologie"].append(f)
        blocks = [] if themes else [_missing("Aucun fait saisi sur la technologie et l'innovation.")]
        for theme, facts in themes.items():
            blocks += [{"type": "subtitle", "text": theme}, self.facts_table(facts)]
        papers = [f"{' '.join(d['title'].split())} ({_day(d['published_at'])}) {self.sources.article(d)}"
                  for d in self.docs if d.get("source_type") == "arxiv"][:MAX_ARTICLES]
        if papers:
            blocks += [{"type": "subtitle", "text": "Publications scientifiques récentes (arXiv)"},
                       _p("Trouvées par la collecte. Les articles d'arXiv ne sont pas encore tous relus par des chercheurs."),
                       _list(papers)]
        return blocks + self.articles("technologie")

    def customers(self) -> list[dict]:
        insights, facts = self.dashboard["insights"], self.of("client")
        blocks = [self.facts_table(facts)] if facts else [_missing("Aucun fait saisi sur les clients.")]
        concerns = {**{t.name: "|".join(rf"\b{re.escape(w)}" for w in t.words) for t in self.settings.customer_topics}, **CONCERNS}
        counts = Counter(name for d in self.docs for name, pattern in concerns.items()
                         if re.search(pattern, _headline(d)[0], re.IGNORECASE))
        if counts:
            blocks.append(_bars(f"Sujets repérés dans {len(self.docs)} titres d'articles", "articles", counts.most_common()))
        tone = insights["tone"]
        if self.docs:
            blocks.append(_p(f"Ton des titres : {tone['positif']} positifs, {tone['negatif']} négatifs et "
                             f"{tone['indetermine']} sans ton repérable. Ces règles lisent mal les titres courts et ne "
                             "lisent pas l'arabe : c'est un indice, pas une mesure de satisfaction."))
        return blocks + self.articles("clients")

    def risks(self) -> list[dict]:
        blocks = []
        risks = sorted(self.analysis.get("risks", []), key=lambda r: -r["likelihood"] * r["impact"])
        if risks:
            blocks += [_table(["Risque", "Type", "Probabilité", "Impact", "Niveau", "Réponse proposée", "Source"],
                              [[r["name"], r["type"], f"{r['likelihood']}/5", f"{r['impact']}/5",
                                f"{r['likelihood'] * r['impact']}/25", r["mitigation"], self.cited(r["facts"])]
                               for r in risks], [22, 16, 11, 9, 9, 28, 10]),
                       _p("Probabilité et impact sont des avis à discuter en groupe. Niveau = probabilité x impact.")]
        else:
            blocks.append(_missing("Aucun risque évalué."))
        if facts := self.of("reglementation", "risque"):
            blocks += [{"type": "subtitle", "text": "Faits à surveiller"}, self.facts_table(facts)]
        return blocks + self.articles("reglementation")

    def kpis(self) -> list[dict]:
        rows = [[f["metric"], f.get("definition") or f["subject"], _value(f), f["period"] or "-", self.sources.fact(f)]
                for f in self.key_facts]
        if self.priced:
            rows.append(["Prix médian des produits suivis", f"Médiane des prix de {len(self.priced)} produits",
                         f"{_number(statistics.median(m['price'] for m in self.priced))} {self.currency}",
                         "Au jour de la lecture", "Calcul, partie 4"])
        dates = [d["published_at"][:10] for d in self.docs if d["published_at"]]
        rows.append(["Articles analysés", "Articles collectés liés au projet, sans doublons", str(len(self.docs)),
                     f"{_day(min(dates))} au {_day(max(dates))}" if dates else "-", "Collecte, partie 10"])
        if self.facts:
            rows.append(["Faits relus", "Faits comparés à leur source par une personne",
                         f"{sum(f['verified'] for f in self.facts)} sur {len(self.facts)}", "-", "Table des faits"])
        blocks = [_table(["Indicateur", "Définition", "Valeur", "Période", "Source"], rows, [22, 34, 17, 20, 12])]
        if not self.key_facts:
            blocks.append(_missing("Aucun indicateur de marché : saisissez des chiffres dans Faits sourcés."))
        elif not self.key_facts_chosen:
            blocks.append(_p("Aucun indicateur clé n'est choisi : les premiers chiffres du marché sont repris. "
                             "Cochez « Indicateur clé » sur les faits à suivre."))
        week, changes = self.dashboard["reference_week"], self.dashboard["weekly_keyword_changes"]
        if week:
            weeks = [w for w in sorted(changes) if w <= week][-12:]
            blocks.append({"type": "lines", "title": "Mentions des mots-clés par semaine terminée", "labels": weeks,
                           "series": {k: [changes[w].get(k, {}).get("count", 0) for w in weeks]
                                      for k, _ in Counter({k: sum(changes[w].get(k, {}).get("count", 0) for w in weeks)
                                                           for k in changes[week]}).most_common(4)}})
        return blocks

    def opportunities(self) -> list[dict]:
        if not self.ranked:
            return [_missing("Aucun segment évalué : complétez la page Opportunités.")]
        criteria = self.analysis["criteria"]
        blocks = [
            _table(["Rang", "Segment", *(f"{c['name']} (poids {c['weight']})" for c in criteria), "Note sur 5"],
                   [[str(i), s["name"], *(str(s["scores"][c["id"]]) for c in criteria), _number(s["total"])]
                    for i, s in enumerate(self.ranked, 1)], [7, 26, *([13] * len(criteria)), 10]),
            _list([f"{s['name']} : {s['reason']} {self.cited(s['facts'])}" for s in self.ranked]),
            _p("Les notes de 1 à 5 et les poids sont des avis, pas des mesures. Les faits cités les justifient, et la "
               "page Opportunités permet de les changer.")]
        if volumes := scenario_volumes(self.analysis, self.facts):
            blocks += [{"type": "subtitle", "text": f"Scénarios {volumes['target']}"},
                       _p(f"Départ : {_value(volumes['fact'])} en {volumes['months']} mois, soit environ "
                          f"{_number(volumes['yearly'])} sur une année au même rythme {self.sources.fact(volumes['fact'])}. "
                          "Les taux de croissance sont des hypothèses, pas des prévisions."),
                       _table(["Scénario", "Croissance", f"Volume ({volumes['label']})", "Hypothèses"],
                              [[s["name"], f"{s['growth']:+g} %".replace(".", ","), f"environ {_number(s['volume'])}",
                                s["assumptions"]] for s in volumes["scenarios"]], [14, 13, 23, 50])]
        if items := sorted(self.analysis.get("recommendations", []), key=lambda r: r["priority"]):
            blocks += [{"type": "subtitle", "text": "Recommandations"},
                       _table(["Priorité", "Action", "Délai", "Indicateur de suivi", "Source"],
                              [[str(r["priority"]), r["action"], r["horizon"], r["indicator"], self.cited(r["facts"])]
                               for r in items], [9, 42, 14, 25, 10])]
        return blocks

    def appendix(self) -> list[dict]:
        run = next((r for r in self.project["runs"] if r.get("queries") and r["status"] == "Succès"), None)
        levels = Counter(f["confidence"] for f in self.facts)
        blocks = [
            {"type": "subtitle", "text": "Méthode"},
            _list(["Les faits sont saisis dans une table : source, date de lecture et niveau de confiance sont obligatoires.",
                   "Les articles sont trouvés par des recherches enregistrées, puis nettoyés et débarrassés des doublons.",
                   "Le classement des segments est une moyenne pondérée de notes données par des personnes.",
                   "Confiance élevée : source officielle, ou même chiffre dans deux sources. Moyenne : une seule source "
                   "identifiée, ou sources en désaccord. Faible : estimation ou chiffre ancien."]),
            {"type": "subtitle", "text": "Confiance"},
            _p(f"{len(self.facts)} faits : {levels['elevee']} de confiance élevée, {levels['moyenne']} moyenne et "
               f"{levels['faible']} faible. {sum(not f['verified'] for f in self.facts)} restent à relire par une personne."),
            {"type": "subtitle", "text": "Limites"},
            _list(["Google News et GDELT ne donnent que les titres et les liens, pas le texte des articles.",
                   "Les prix et les caractéristiques sont ceux affichés le jour de la lecture. Ils peuvent changer.",
                   *self.settings.limits,
                   "Les notes, risques et scénarios sont des avis"
                   + ("." if self.analysis.get("reviewed") else " proposés, encore à relire par le groupe.")]),
            {"type": "subtitle", "text": "Journal des recherches"}]
        if run:
            blocks += [_p(f"Collecte du {run['started_at']}. Les mêmes recherches peuvent être relancées depuis la page Collecter."),
                       _table(["Recherche", "Requête exacte", "Résultat"],
                              [[q["name"], {"text": q["query"] or urlparse(q["url"]).netloc, "url": q["url"]},
                                q["error"] or (f"{q['documents']} article(s)" if q["read"] else "Rien reçu")] for q in run["queries"]], [25, 58, 17])]
        else:
            blocks.append(_missing("Aucune collecte avec un journal."))
        rows = [[str(s["number"]), {"text": s["name"], "url": s["url"]}, urlparse(s["url"]).netloc, s["kind"],
                 _day(s["published"]), _day(s["collected"])] for s in self.sources.rows.values()]
        blocks += [{"type": "subtitle", "text": "Registre des sources"},
                   _table(["N°", "Source (lien)", "Site", "Type", "Publiée le", "Lue le"], rows, [6, 32, 25, 15, 11, 11])
                   if rows else _missing("Aucune source citée.")]
        return blocks


SECTIONS = [
    ("Résumé et décisions à prendre", "summary"), ("Vue du marché", "market"),
    ("Concurrents", "competitors"), ("Produits et prix par segment", "products"),
    ("Technologie et innovation", "technology"), ("Clients et médias", "customers"),
    ("Risques", "risks"), ("Tableau de bord des indicateurs", "kpis"),
    ("Opportunités, scénarios et recommandations", "opportunities"), ("Annexe", "appendix"),
]


def report_evidence(project: dict[str, Any], dashboard: dict[str, Any], bundles: list[dict[str, Any]]) -> dict[int, list[Evidence]]:
    return _Builder(project, project.get("facts", []), project.get("analysis"), dashboard, bundles, datetime.now()).agent_evidence


def build_report(project: dict[str, Any], dashboard: dict[str, Any], bundles: list[dict[str, Any]],
                 generated_at: datetime | None = None) -> dict[str, Any]:
    """Contenu du rapport ; `project` est le projet complet, avec ses faits, son analyse et son journal."""
    generated_at = generated_at or datetime.now()
    builder = _Builder(project, project.get("facts", []), project.get("analysis"), dashboard, bundles, generated_at)
    # L'annexe vient en dernier : elle liste toutes les sources citées avant elle.
    sections = [{"number": i, "title": title, "blocks": builder.written(i) + getattr(builder, method)()}
                for i, (title, method) in enumerate(SECTIONS, 1)]
    return {"title": f"Rapport de veille : {project['name']}", "goal": project["goal"],
            "generated_at": generated_at.strftime("%d/%m/%Y à %H:%M"), "sections": sections}


# =============== mise en page PDF ===============

def _cell_text(pdf: _Report, cell: Any) -> str:
    return pdf.clean(cell["text"] if isinstance(cell, dict) else cell)


def _pdf_table(pdf: _Report, block: dict) -> None:
    pdf.set_font("Helvetica", "", 8)
    pdf.set_draw_color(207, 201, 218)
    pdf.set_fill_color(255, 255, 255)  # sinon la table reprend la couleur du dernier graphique
    with FPDF.table(pdf, col_widths=block["widths"], line_height=4.2, padding=1, text_align="LEFT",
                    headings_style=FontFace(emphasis="BOLD", fill_color=(241, 238, 252))) as table:
        for row in [block["headers"], *block["rows"]]:
            line = table.row()
            for cell in row:
                line.cell(_cell_text(pdf, cell), link=cell["url"] if isinstance(cell, dict) else None)
    pdf.ln(3)


def _pdf_bars(pdf: _Report, block: dict) -> None:
    """Barres horizontales ; la colonne des noms est plus large que dans le rapport court."""
    items = [i for i in block["items"] if i[1] > 0]
    if not items:
        return
    pdf._reserve(len(items) * 7 + 14)
    pdf.para(block["title"], 9, "B")
    left, width = pdf.l_margin + 52, pdf.epw - 52 - 34
    top = max(v for _, v in items)
    for name, value in items:
        y = pdf.get_y() + 1
        pdf.set_font("Helvetica", "", 8)
        pdf.set_xy(pdf.l_margin, y)
        pdf.cell(50, 5, pdf.clean(name)[:34])
        pdf.set_fill_color(91, 63, 214)
        pdf.rect(left, y, max(width * value / top, 0.5), 5, style="F")
        pdf.set_xy(left + width * value / top + 1.5, y)
        pdf.cell(32, 5, pdf.clean(f"{_number(value)} {block['unit']}".strip()))
        pdf.set_xy(pdf.l_margin, y + 6)
    pdf.ln(3)


def report_pdf(report: dict[str, Any]) -> bytes:
    pdf = _Report(report["title"].removeprefix("Rapport de veille : "))
    pdf.set_title(pdf.clean(report["title"]))
    pdf.add_page()
    pdf.h1(report["title"])
    pdf.para(f"{report['goal']}. Généré le {report['generated_at']}. Les numéros entre crochets renvoient au registre "
             "des sources, dans l'annexe.", 9)
    for section in report["sections"]:
        if pdf.get_y() > 235:
            pdf.add_page()
        pdf.h2(f"{section['number']}. {section['title']}")
        for block in section["blocks"]:
            if block["type"] == "text":
                pdf.para(block["text"], 9)
                pdf.ln(1)
            elif block["type"] == "missing":
                pdf.para(f"Donnée manquante. {block['text']}", 9, "I")
                pdf.ln(1)
            elif block["type"] == "subtitle":
                pdf._reserve(25)
                pdf.ln(2)
                pdf.para(block["text"], 10, "B")
                pdf.ln(1)
            elif block["type"] == "list":
                for item in block["items"]:
                    pdf.para(f"- {item}", 9)
                pdf.ln(2)
            elif block["type"] == "table":
                _pdf_table(pdf, block)
            elif block["type"] == "bars":
                _pdf_bars(pdf, block)
            elif block["type"] == "lines":
                pdf.para(block["title"], 9, "B")
                pdf.line_chart(block["labels"], block["series"], y_title="Mentions")
    return bytes(pdf.output())
