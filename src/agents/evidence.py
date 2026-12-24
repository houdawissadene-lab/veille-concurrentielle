"""Contrôle des phrases écrites par le modèle : une phrase passe si ses sources existent et la soutiennent.

Le contrôle porte sur les chiffres, les noms propres, le sens d'évolution et les mots importants.
Il ne remplace pas la relecture humaine : une phrase peut être bien sourcée et mal interprétée.
"""
import re
import unicodedata
from dataclasses import dataclass

MIN_SUPPORT = 0.6  # part des mots importants de la phrase qui doivent se trouver dans les sources citées

_STOPWORDS = set("""
ainsi alors apres article articles aussi autre autres avant avec avoir cela cette celle celui ceux chez comme contre
dans depuis donc dont elle elles encore entre environ etait etaient etant etre fait font hors leur leurs lors mais meme
moins montre indique indiquent selon notre nous parmi pendant peut peuvent plus plusieurs pour pourrait quand quelque
representent represente sans sera seulement soit sont sous sur tous tout toute toutes tres une vers atteint atteignent
affiche affichent propose proposent coute coutent elevent eleve seleve source sources titre titres periode valeur
actuellement notamment egalement cependant enregistre enregistrent pese pesent contient contiennent mesure mesurent
dispose disposent disponible disponibles compte comptent existe existent vend vendent vendu vendue vendus vendues""".split())
_UP = r"\b(?:hausse|augment|progress|croissance|croit|croissent|grimp|bondi|en plein essor|doubl)"
_DOWN = r"\b(?:baiss|recul|chut|diminu|ralenti|effondr|decroi)"
_NEGATION = r"\b(?:aucune?|jamais|ne|n|pas|sans|absence|ni)\b"
_SUPERLATIVE = r"\b(?:leader|premiere?|meilleure?s?|principale?s?|seule?s?|dominant|domine|moins cher|plus (?:cher|grand|eleve|vendu)\w*)\b"


@dataclass(frozen=True)
class Evidence:
    """Un fait saisi ou un titre d'article, tel qu'il est montré au modèle."""
    id: str
    kind: str  # « fait » ou « article »
    text: str
    url: str
    ref: str  # identifiant stable dans le projet
    subject: str = ""  # de quoi parle un fait : un pays, une marque, un produit
    quote: str = ""  # citation exacte d'un titre d'article


def plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.replace("’", "'").casefold())
    return "".join(c for c in text if not unicodedata.combining(c))


def _located_numbers(text: str) -> list[tuple[int, str]]:
    """(position, nombre) ; « % », « million » et « milliard » font partie du nombre."""
    found = []
    # Un espace ne sépare des milliers que devant trois chiffres : « 1 916 », mais pas « 2026 100 ».
    for match in re.finditer(r"(\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?!\d)(?:[.,]\d+)?|\d+(?:[.,]\d+)*)\s*(%|milliards?|millions?)?", text):
        raw = re.sub(r"\s", "", match.group(1))
        parts = re.split(r"[.,]", raw)
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3 and parts[0] != "0"):
            value = "".join(parts)  # séparateur de milliers
        else:
            value = ".".join(parts)
        scale = (match.group(2) or "").rstrip("s")
        found.append((match.start(), f"{float(value):.6f}".rstrip("0").rstrip(".") + (f" {scale}" if scale else "")))
    return found


def numbers(text: str) -> set[str]:
    """Nombres du texte sous une forme commune : « 1 916 », « 1916 » et « 1 916,0 » sont égaux."""
    return {number for _, number in _located_numbers(text)}


def _misattributed(statement: str, sources: list[Evidence]) -> str:
    """Avec deux sources, chaque chiffre doit suivre le sujet de sa source : sinon « A : 10, B : 20 » peut s'inverser."""
    said = _located_numbers(statement)
    owners = {n: [s for s in sources if n in numbers(s.text)] for _, n in said}
    if len(sources) < 2 or all(len(o) == len(sources) for o in owners.values()):
        return ""
    # plain() garde la longueur des lettres accentuées usuelles : les positions restent comparables.
    text = plain(statement)
    places = sorted((m.start(), s.id) for s in sources if s.subject for m in re.finditer(re.escape(plain(s.subject)), text))
    if len({plain(s.subject) for s in sources}) < len(sources) or {i for _, i in places} != {s.id for s in sources}:
        return "deux sources, mais on ne peut pas vérifier à laquelle appartient chaque chiffre"
    for position, number in said:
        before = [i for at, i in places if at <= position]
        subject = before[-1] if before else places[0][1]
        if subject not in {s.id for s in owners[number]}:
            return f"chiffre attribué au mauvais sujet : {number}"
    return ""


def _stems(text: str) -> set[str]:
    return {w[:6] for w in re.findall(r"[^\W\d_]{4,}", plain(text)) if w not in _STOPWORDS}


def _names(text: str) -> set[str]:
    """Mots avec une majuscule ailleurs qu'en début de phrase : marques, pays, sigles."""
    words = re.finditer(r"(?<![\w'’])[A-ZÀ-Þ][\w-]*", text)
    names = set()
    for match in words:
        start = text[:match.start()].rstrip()
        if (start and start[-1] not in ".!?:;«\"") or (match.group().isupper() and len(match.group()) > 1):
            names.add(plain(match.group()))
    return names


def problem(statement: str, sources: list[Evidence]) -> str:
    """Raison de refuser la phrase, ou chaîne vide si elle passe tous les contrôles."""
    if not sources:
        return "aucune source réelle citée"
    if len(sources) == 1 and sources[0].kind == "article":
        return "" if statement == sources[0].quote else "titre d'article reformulé : seule la citation exacte est admise"
    text = " ".join(s.text for s in sources)
    source_plain = plain(text)
    said = plain(statement)
    if unknown := numbers(statement) - numbers(text):
        return f"chiffre absent des sources : {', '.join(sorted(unknown))}"
    if unknown := {n for n in _names(statement) if n not in source_plain}:
        return f"nom absent des sources : {', '.join(sorted(unknown))}"
    if wrong := _misattributed(statement, sources):
        return wrong
    for direction, label in ((_UP, "hausse"), (_DOWN, "baisse")):
        if re.search(direction, said) and not re.search(direction, source_plain):
            return f"{label} non indiquée par les sources"
    if bool(re.search(_NEGATION, said)) != bool(re.search(_NEGATION, source_plain)):
        return "négation ajoutée ou oubliée"
    if (claim := re.search(_SUPERLATIVE, said)) and not re.search(_SUPERLATIVE, source_plain):
        return f"jugement absent des sources : « {claim.group()} »"
    stems = _stems(statement)
    if not stems:
        return "phrase sans contenu"
    support = len(stems & _stems(text)) / len(stems)
    if support < MIN_SUPPORT:
        return f"sens trop éloigné des sources ({support:.0%} des mots importants retrouvés)"
    # Chaque source citée doit servir : sinon le modèle peut décorer une phrase de références.
    for source in sources:
        if not stems & _stems(source.text) and not numbers(statement) & numbers(source.text):
            return f"la source {source.id} n'a pas de rapport avec la phrase"
    return ""
