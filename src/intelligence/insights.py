"""Analyse détaillée : résumé, part de mentions, thèmes, ton, articles à lire et SWOT.

Tout repose sur des règles simples (listes de mots français et anglais), sans service
payant. Google News et GDELT ne donnent que les titres : un article sans mot connu reste sans thème
et sans ton, et chaque résultat est à relire avant une décision.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from datetime import datetime, timedelta
from typing import Any

from src.common.models import CleanDocument
from src.intelligence.analyzer import keyword_trends_by_week, weekly_trend_changes
from src.intelligence.competitors import SWOT_TOPIC_RULES, _competitor_names

# Une page web entière parle de tout : seul le début du texte sert au classement.
MAX_CHARS = 400
MAX_HIGHLIGHTS = 8
MAX_SOURCES = 5
RECENT_DAYS = 14

# Expressions cherchées dans un texte sans accents et en minuscules, en début de mot.
THEMES = {
    "Prix et promotions": (
        r"prix\b|promo|soldes?\b|black friday|remise|reduction|destockage|tarif|gratuit|moitie prix"
        r"|bons? plans?|pric(?:e|es|ing)\b|discount|(?:best|black friday|sneaker) deals?\b|[-–] ?\d+ ?(?:%|€)|\d+(?:[.,]\d+)? ?(?:€|euros?\b)"),
    "Nouveautés et lancements": (
        r"lance(?:nt|r|ment|ments)?\b|relance|nouve(?:au|aux|l|lle|lles|aute|autes)\b|devoil|deploie|sort(?:ie|ent)?\b|decouvrez|disponible|present(?:e|ation)\b"
        r"|inedit|premieres? images?|introducing|launch|unveil|preview\b|first look|new\b|releases?\b"),
    "Partenariats et collaborations": (
        r"collab|partenaire|partenariat|s'associe|s'alli|en association avec|partner|team(?:s|ed)? up"
        r"|[\w.]+ x (?=[a-z])"),
    "Finance et marchés": (
        r"bourse|boursi|chiffre d'affaires|benefice|milliards?\b|investi|leve(?:e)? de fonds|valorisation|actionnaire"
        r"|nasdaq|resultats? (?:trimestriel|financier|annuel)|ipo\b|shares?\b|revenue|earnings|billion"),
    "Justice et réglementation": (
        r"proces\b|plaintes?\b|justice\b|tribunal|reglement|loi\b|lois\b|amende|interdi|condamn|contrefacon"
        r"|lawsuit|sue[sd]?\b|regulat|antitrust|ai act"),
    "Incidents et sécurité": (
        r"pannes?\b|bugs?\b|failles?\b|fuites? de donnees|cyber|pirat|hack|securite|dangers?\b|dangereu"
        r"|incidents?\b|outage|breach|security|recall"),
    "Emploi et organisation": (
        r"emplois?\b|licenci|recrut|pdg\b|ceo\b|greve|fermeture|baisse le rideau|embauche|nomme[e]?\b|layoff|hiring"),
    "Tendances et popularité": (
        r"tendances?\b|succes\b|plebiscit|s'arrach|craqu|incontournable|a la mode|populaire|best-?seller|trend"),
    "Environnement": (
        r"environnement|ecolog|durable|recycl|climat|carbone|electricite|sustainab|climate"),
}

POSITIVE = (
    r"succes\b|records?\b|croissance|gagnant|s'envole|sedui|plebiscit|bluffant|meilleure?s?\b|craqu|leader"
    r"|innovant|innovation|distingue|recompense|reussi|triomphe|incontournable|revolutionne|performance"
    r"|ameliore|best\b|soars?\b|wins?\b|growth|praise|award")
NEGATIVE = (
    r"pannes?\b|crise|chute(?! de -?\d)|recul|plaintes?\b|accus|sabotage|echec|echou|critique|dangers?\b|dangereu|menace(?:nt|r)\b"
    r"|crain|licenci|amende|pirat|failles?\b|erreurs?\b|pertes?\b|retard|scandale|boycott"
    r"|contrefacon|defauts?\b|penurie|faillite|polemique|deception|inquiet|lawsuit|fails?\b|outage|recall|shortage")

SWOT_SIGNALS = {
    "strengths": {
        "Lancements et nouveautés": THEMES["Nouveautés et lancements"],
        "Succès et popularité": r"succes\b|records?\b|plebiscit|s'arrach|craqu|leader|incontournable|best-?seller|gagnant",
        "Innovation, qualité ou performance": r"innov|qualite|quality|performance|revolutionne",
    },
    "weaknesses": {
        "Pannes, défauts ou erreurs": r"pannes?\b|bugs?\b|defauts?\b|erreurs?\b|recall|outage",
        "Critiques et polémiques": r"critique|polemique|scandale|boycott|accus|deception",
        "Retards ou reculs": r"retard|recul|chute(?! de -?\d)|echec|echou|pertes?\b|licenci|delay",
    },
    "opportunities": {
        "Partenariats et collaborations": THEMES["Partenariats et collaborations"],
        "Croissance, demande ou expansion": r"croissance|demande\b|expansion|growth|opportunit|nouveaux marches",
        "Financement et marchés": r"bourse|leve(?:e)? de fonds|investi|ipo\b",
    },
    "threats": {
        "Pression de la concurrence": r"concurren|rival|competit",
        "Justice et réglementation": THEMES["Justice et réglementation"],
        "Risques, sécurité ou pénurie": r"risque|penurie|failles?\b|pirat|cyber|menace(?:nt|r)\b|shortage|breach",
    },
}


def _plain(text: str) -> str:
    """Minuscules, sans accents, apostrophes simples."""
    decomposed = unicodedata.normalize("NFD", text.replace("’", "'").lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _pattern(expression: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w)(?:{expression})")


_THEMES = {name: _pattern(e) for name, e in THEMES.items()}
_POSITIVE, _NEGATIVE = _pattern(POSITIVE), _pattern(NEGATIVE)
_SWOT = {
    category: {
        label: _pattern(e) for label, e in {
            **signals, "Autres signaux": "|".join(re.escape(_plain(t)) for t in SWOT_TOPIC_RULES[category]),
        }.items()
    } for category, signals in SWOT_SIGNALS.items()
}


def _date(value: Any) -> datetime | None:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _articles(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ce que les règles ont repéré dans chaque document."""
    articles = []
    for row in rows:
        doc = row.get("document_record") or {}
        title = str(doc.get("title") or "")
        source = str(row.get("source_name") or doc.get("source_name") or "")
        # Ces recherches écrivent « Titre - Média ».
        searched = source.startswith(("Google News", "GDELT"))
        headline, _, publisher = title.rpartition(" - ") if searched else (title, "", source)
        headline = headline or title
        body = str(doc.get("clean_text") or "").removeprefix(title)
        if publisher and searched:
            body = body.replace(publisher, "")
        text = _plain(f"{headline}. {body[:MAX_CHARS]}")
        if re.search(r"resol|resou", text):
            text = text.replace("probleme", "")  # un problème résolu n'est pas une faiblesse
        good, bad = len(_POSITIVE.findall(text)), len(_NEGATIVE.findall(text))
        articles.append({
            "record_id": str(row.get("record_id") or doc.get("record_id") or ""),
            "title": headline, "url": str(row.get("source_url") or doc.get("source_url") or ""),
            "publisher": publisher or source,
            "published": _date(row.get("published_at") or doc.get("published_at")),
            "competitors": _competitor_names({**row, "document_record": doc}),
            "keywords": list(doc.get("keywords_found") or []),
            "themes": [name for name, p in _THEMES.items() if p.search(text)],
            "tone": "positif" if good > bad else "negatif" if bad > good else None,
            "text": text,
        })
    return articles


def _tone(articles: list[dict[str, Any]]) -> dict[str, int]:
    counts = Counter(a["tone"] for a in articles)
    return {"positif": counts["positif"], "negatif": counts["negatif"], "indetermine": counts[None]}


def _weekly_competitors(articles: list[dict[str, Any]]) -> dict[str, dict[str, dict]]:
    """Même calcul de variation que pour les mots-clés, appliqué aux concurrents."""
    docs = [CleanDocument(a["publisher"], a["url"], a["title"], "",
                          a["published"].isoformat() if a["published"] else "", a["competitors"]) for a in articles]
    return weekly_trend_changes(keyword_trends_by_week(docs))


def _competitor_details(articles, weekly, week) -> list[dict[str, Any]]:
    counts = Counter(name for a in articles for name in a["competitors"])
    total = sum(counts.values())
    details = []
    for name, count in counts.most_common():
        own = [a for a in articles if name in a["competitors"]]
        details.append({
            "competitor": name, "documents": count, "share_pct": round(100 * count / total, 1),
            "last_week": weekly.get(week, {}).get(name) if week else None,
            "tone": _tone(own),
            "themes": dict(Counter(t for a in own for t in a["themes"]).most_common()),
            "publishers": dict(Counter(a["publisher"] for a in own).most_common(5)),
        })
    return details


def _same_story(a: set[str], b: set[str]) -> bool:
    common = len(a & b)
    return common >= 3 and common / len(a | b) >= 0.5


def _highlights(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Articles à lire en premier : sujets repris par plusieurs médias, puis signaux et date."""
    dated = [a["published"] for a in articles if a["published"]]
    recent = max(dated) - timedelta(days=RECENT_DAYS) if dated else None
    stories: list[dict[str, Any]] = []
    for article in sorted(articles, key=lambda a: a["published"].timestamp() if a["published"] else 0, reverse=True):
        if article["publisher"].startswith(("http", "Mastodon")):
            continue  # site sans nom de média ou message d'un réseau social : souvent des annonces
        words = {w for w in re.findall(r"\w{4,}", _plain(article["title"]))}
        for story in stories:
            if _same_story(words, story["words"]):
                story["publishers"].add(article["publisher"])
                break
        else:
            stories.append({"article": article, "words": words, "publishers": {article["publisher"]}})

    def rank(story):
        a = story["article"]
        fresh = bool(recent and a["published"] and a["published"] >= recent)
        score = (3 * (len(story["publishers"]) - 1) + 2 * (len(a["competitors"]) > 1)
                 + min(len(a["themes"]), 2) + (a["tone"] is not None) + 2 * fresh)
        return score, a["published"].timestamp() if a["published"] else 0

    result = []
    for story in sorted(stories, key=rank, reverse=True)[:MAX_HIGHLIGHTS]:
        a, media = story["article"], len(story["publishers"])
        reasons = [f"repris par {media} médias"] if media > 1 else []
        if len(a["competitors"]) > 1:
            reasons.append(f"cite {len(a['competitors'])} concurrents")
        if a["tone"]:
            reasons.append(f"ton {'positif' if a['tone'] == 'positif' else 'négatif'}")
        result.append({
            "title": a["title"], "url": a["url"], "publisher": a["publisher"],
            "published": a["published"].isoformat() if a["published"] else None,
            "media_count": media,
            "reasons": reasons + [t.lower() for t in a["themes"][:2]],
        })
    return result


def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'s' if count > 1 else ''}"


def _summary(articles, details, themes, keyword_changes, week, highlights) -> list[str]:
    """Quelques phrases qui reprennent les chiffres affichés plus bas."""
    if not articles:
        return []
    lines = []
    dates = sorted(a["published"] for a in articles if a["published"])
    publishers = Counter(a["publisher"] for a in articles)
    top, top_count = publishers.most_common(1)[0]
    period = f" publiés entre le {dates[0]:%d/%m/%Y} et le {dates[-1]:%d/%m/%Y}" if dates else ""
    lines.append(f"{_plural(len(articles), 'article')}{period}, venant de {_plural(len(publishers), 'média')}. "
                 f"Le plus présent est {top} ({top_count}).")
    if len(details) > 1:
        first, second = details[:2]
        if first["documents"] == second["documents"]:
            lines.append(f"{first['competitor']} et {second['competitor']} sont cités autant l'un que l'autre "
                         f"({_plural(first['documents'], 'article')} chacun).")
        else:
            lines.append(f"{first['competitor']} est le concurrent le plus cité, avec {first['share_pct']:.0f} % des "
                         f"mentions ({_plural(first['documents'], 'article')}), devant {second['competitor']} "
                         f"({_plural(second['documents'], 'article')}).")
    elif details:
        lines.append(f"Seul {details[0]['competitor']} est cité parmi vos concurrents "
                     f"({_plural(details[0]['documents'], 'article')}).")
    changes = keyword_changes.get(week, {}) if week else {}
    moved = [(k, c) for k, c in changes.items() if c["change"]]
    if moved:
        keyword, c = max(moved, key=lambda kc: abs(kc[1]["change"]))
        lines.append(f"Le mot-clé qui bouge le plus est « {keyword} » : {c['previous_count']} puis "
                     f"{_plural(c['count'], 'mention')} la dernière semaine terminée ({week}).")
    if themes:
        lines.append("Thèmes les plus fréquents : " + ", ".join(
            f"{t['theme'].lower()} ({t['count']})" for t in themes[:3]) + ".")
    leading = [(d["competitor"], next(iter(d["themes"]))) for d in details[:3] if d["themes"]]
    if len({theme for _, theme in leading}) > 1:
        lines.append("Thème principal par concurrent : " + ", ".join(
            f"{theme.lower()} pour {name}" for name, theme in leading) + ".")
    tone = _tone(articles)
    known = tone["positif"] + tone["negatif"]
    if known:
        lines.append(f"Le ton est repérable dans {_plural(known, 'article')} sur {len(articles)} : "
                     f"{_plural(tone['positif'], 'positif')}, {_plural(tone['negatif'], 'négatif')}.")
    shared = max(highlights, key=lambda h: h["media_count"], default=None)
    if shared and shared["media_count"] > 1:
        lines.append(f"Sujet le plus repris parmi les articles à lire : « {shared['title']} » "
                     f"({shared['media_count']} médias).")
    return lines


def detailed_insights(rows: list[dict[str, Any]], keyword_changes: dict[str, dict[str, dict]],
                      week: str | None) -> dict[str, Any]:
    """Analyse détaillée des documents ; `week` est la dernière semaine terminée."""
    articles = _articles(rows)
    weekly = _weekly_competitors(articles)
    details = _competitor_details(articles, weekly, week)
    themes = [{"theme": theme, "count": count,
               "by_competitor": {d["competitor"]: d["themes"].get(theme, 0) for d in details}}
              for theme, count in Counter(t for a in articles for t in a["themes"]).most_common()]
    highlights = _highlights(articles)
    return {
        "summary": _summary(articles, details, themes, keyword_changes, week, highlights),
        "competitors": details,
        "weekly_competitor_counts": {w: {n: c["count"] for n, c in row.items()} for w, row in weekly.items()},
        "themes": themes,
        "without_theme": sum(1 for a in articles if not a["themes"]),
        "tone": _tone(articles),
        "publishers": dict(Counter(a["publisher"] for a in articles).most_common(8)),
        "highlights": highlights,
    }


def detailed_swot(competitor: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """SWOT par type de signal : nombre d'articles et quelques sources pour chacun.

    Même format que `rule_based_swot`. Un mot dans un titre ne prouve pas un fait :
    chaque proposition est à vérifier par un humain.
    """
    articles = [a for a in _articles(rows)
                if competitor.casefold() in {n.casefold() for n in a["competitors"]} and a["url"] and a["record_id"]]
    articles.sort(key=lambda a: a["published"].timestamp() if a["published"] else 0, reverse=True)
    findings: dict[str, list[dict[str, Any]]] = {}
    sources: dict[str, dict[str, str]] = {}
    for category, signals in _SWOT.items():
        found, used = [], set()
        for label, pattern in signals.items():
            matches = [a for a in articles if a["record_id"] not in used and pattern.search(a["text"])]
            if not matches:
                continue
            used.update(a["record_id"] for a in matches)
            shown = matches[:MAX_SOURCES]
            sources.update({a["record_id"]: {"title": a["title"], "url": a["url"]} for a in shown})
            found.append({"statement": f"{label} : {_plural(len(matches), 'article')}", "count": len(matches),
                          "source_ids": [a["record_id"] for a in shown]})
        findings[category] = sorted(found, key=lambda f: f["count"], reverse=True)
    return {"competitor": competitor, "swot": findings, "sources": sources,
            "requires_human_review": True, "method": "keyword_rules"}
