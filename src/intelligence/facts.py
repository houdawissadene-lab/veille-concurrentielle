"""Faits sourcés d'un projet : ventes, prix, caractéristiques, règles, risques.

Un fait est saisi ou importé par un humain, jamais extrait automatiquement d'un article.
Sans source, sans date de consultation ou sans niveau de confiance, il est refusé.
"""
import csv
import io
import re
import uuid
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from src.sources.selection import is_web_url

CATEGORIES = {
    "marche": "Marché", "modele": "Produit",
    "technologie": "Technologie", "client": "Client", "reglementation": "Réglementation", "risque": "Risque",
}
# Anciennes catégories propres à l'électrique : elles deviennent des sous-thèmes de « Technologie ».
FORMER_CATEGORIES = {"batterie": "Batteries", "recharge": "Recharge"}
CONFIDENCES = {"elevee": "Élevée", "moyenne": "Moyenne", "faible": "Faible"}

CSV_FIELDS = ["category", "subject", "metric", "value", "unit", "segment", "period", "source_name", "source_url",
              "source_date", "collected_on", "confidence", "verified", "note", "key_indicator", "definition"]
MAX_FACTS = 1000


def upgrade_fact(fact: dict[str, Any]) -> dict[str, Any]:
    """Fait enregistré ou exporté avec une ancienne catégorie, au format actuel."""
    if theme := FORMER_CATEGORIES.get(fact.get("category")):
        return {**fact, "category": "technologie", "segment": fact.get("segment") or theme}
    return fact


class FactBody(BaseModel):
    category: Literal["marche", "modele", "technologie", "client", "reglementation", "risque"]
    subject: str = Field(min_length=1, max_length=120)  # un produit, une marque, un pays
    metric: str = Field(min_length=1, max_length=120)  # « Prix de départ », « Ventes »
    value: str = Field(min_length=1, max_length=400)  # un nombre dès qu'une unité est donnée
    unit: str = Field(default="", max_length=30)
    segment: str = Field(default="", max_length=60)  # segment du marché, ou sous-thème de la technologie
    period: str = Field(default="", max_length=60)  # période mesurée : « janvier-novembre 2026 »
    source_name: str = Field(min_length=1, max_length=120)
    source_url: str = Field(max_length=1000)
    source_date: date | None = None  # publication de la source, si elle est connue
    collected_on: date  # jour où la source a été lue
    confidence: Literal["elevee", "moyenne", "faible"]
    verified: bool = False  # relu par une personne du groupe
    note: str = Field(default="", max_length=600)
    key_indicator: bool = False  # repris dans le résumé et le tableau de bord du rapport
    definition: str = Field(default="", max_length=200)  # ce que mesure l'indicateur

    @model_validator(mode="before")
    @classmethod
    def current_category(cls, data):
        return upgrade_fact(data) if isinstance(data, dict) else data

    @field_validator("*", mode="before")
    @classmethod
    def strip(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("source_date", mode="before")
    @classmethod
    def empty_date(cls, value):
        return value or None

    @field_validator("source_url")
    @classmethod
    def web_url(cls, value):
        if not is_web_url(value):
            raise ValueError("l'adresse de la source doit commencer par http:// ou https://")
        return value

    @model_validator(mode="after")
    def number_with_unit(self):
        """« 215 000 » avec l'unité MAD devient « 215000 », pour pouvoir comparer et tracer."""
        if self.unit:
            compact = re.sub(r"[\s\u00a0\u202f]", "", self.value).replace(",", ".")
            if not re.fullmatch(r"[+-]?\d+(\.\d+)?", compact):
                raise ValueError(f"« {self.value} » n'est pas un nombre alors qu'une unité est donnée")
            self.value = compact
        return self


class ImportRefused(ValueError):
    """Le fichier contient au moins une ligne refusée : rien n'est importé."""


def fact_key(fact: dict[str, Any]) -> tuple:
    """Deux lignes de même clé décrivent la même mesure dans la même source : la seconde remplace la première."""
    return tuple(str(fact[f]).casefold() for f in ("category", "subject", "metric", "segment", "period", "source_url"))


def new_fact(body: FactBody, fact_id: str | None = None) -> dict[str, Any]:
    return {"id": fact_id or f"f_{uuid.uuid4().hex[:12]}", **body.model_dump(mode="json")}


def merge_facts(existing: list[dict], bodies: list[FactBody]) -> tuple[list[dict], int, int]:
    """Renvoie (faits, nombre ajoutés, nombre remplacés)."""
    facts = {fact_key(f): f for f in existing}
    added = updated = 0
    for body in bodies:
        key = fact_key(body.model_dump(mode="json"))
        if key in facts:
            updated += 1
        else:
            added += 1
        facts[key] = new_fact(body, facts[key]["id"] if key in facts else None)
    if len(facts) > MAX_FACTS:
        raise ImportRefused(f"Un projet garde au plus {MAX_FACTS} faits.")
    return list(facts.values()), added, updated


def error_text(errors: list[dict[str, Any]]) -> str:
    """Erreurs de validation en français, avec le nom de la colonne."""
    messages = []
    for e in errors:
        field = str(e["loc"][0]) if e["loc"] else ""
        if e["type"] == "value_error":
            message = str(e["ctx"]["error"])
        elif e["type"] in ("missing", "string_too_short"):
            message = "obligatoire"
        elif e["type"] == "literal_error":
            message = "valeur attendue : " + e["ctx"]["expected"].replace(" or ", " ou ")
        elif e["type"].startswith("date"):
            message = "date attendue au format AAAA-MM-JJ"
        elif e["type"] == "string_too_long":
            message = f"{e['ctx']['max_length']} caractères au plus"
        else:
            message = "valeur refusée"
        messages.append(f"{field} : {message}" if field else message)
    return " ; ".join(messages)


def facts_from_csv(text: str) -> list[FactBody]:
    """Lit un CSV séparé par des virgules ou des points-virgules (Excel français)."""
    text = text.lstrip("\ufeff")
    header = text.split("\n", 1)[0]
    rows = csv.DictReader(io.StringIO(text), delimiter=";" if header.count(";") > header.count(",") else ",")
    missing = [f for f in CSV_FIELDS if f not in (rows.fieldnames or []) and f not in FACT_OPTIONAL]
    if missing:
        raise ImportRefused("Colonnes manquantes : " + ", ".join(missing))
    bodies, errors = [], []
    for row in rows:
        values = {k: v for k, v in row.items() if k in CSV_FIELDS and v is not None}
        if not any(v.strip() for v in values.values()):
            continue
        for field in ("verified", "key_indicator"):
            values[field] = values.get(field, "").strip().lower() in ("oui", "true", "1", "vrai")
        try:
            bodies.append(FactBody(**values))
        except ValidationError as exc:
            errors.append(f"ligne {rows.line_num} : {error_text(exc.errors())}")
    if errors:
        more = f" (et {len(errors) - 5} autres lignes)" if len(errors) > 5 else ""
        raise ImportRefused("Rien n'a été importé. " + " | ".join(errors[:5]) + more)
    return bodies


FACT_OPTIONAL = tuple(name for name, field in FactBody.model_fields.items() if not field.is_required())


def facts_to_csv(facts: list[dict[str, Any]]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_FIELDS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows({**f, **{k: "oui" if f.get(k) else "non" for k in ("verified", "key_indicator")}} for f in facts)
    return buffer.getvalue()
