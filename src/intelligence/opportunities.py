"""Opportunités : notes par segment, scénarios, risques et recommandations.

Les notes, les poids et les hypothèses sont des choix humains, modifiables et visibles.
Le programme calcule seulement le classement et les volumes des scénarios, et relie
chaque choix aux faits sourcés qui le justifient (« sujet|mesure »).
"""
from typing import Any

from pydantic import BaseModel, Field, model_validator


class Criterion(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=60)
    weight: int = Field(ge=0, le=100)
    help: str = Field(default="", max_length=120)


class Segment(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    scores: dict[str, int]
    reason: str = Field(default="", max_length=600)
    facts: list[str] = Field(default_factory=list, max_length=12)


class ScenarioBase(BaseModel):
    """Fait de départ : ventes observées sur `months` mois, ramenées à une année."""
    fact: str
    months: int = Field(ge=1, le=12)
    target: str = Field(max_length=20)
    label: str = Field(max_length=80)


class Scenario(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    growth: float = Field(ge=-100, le=1000)  # en % sur un an
    assumptions: str = Field(default="", max_length=400)


class Recommendation(BaseModel):
    priority: int = Field(ge=1, le=20)
    action: str = Field(min_length=1, max_length=300)
    horizon: str = Field(default="", max_length=40)
    indicator: str = Field(default="", max_length=120)
    facts: list[str] = Field(default_factory=list, max_length=12)


class Risk(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    type: str = Field(default="", max_length=40)
    likelihood: int = Field(ge=1, le=5)
    impact: int = Field(ge=1, le=5)
    mitigation: str = Field(default="", max_length=300)
    facts: list[str] = Field(default_factory=list, max_length=12)


class Analysis(BaseModel):
    criteria: list[Criterion] = Field(default_factory=list, max_length=10)
    segments: list[Segment] = Field(default_factory=list, max_length=15)
    scenario_base: ScenarioBase | None = None
    scenarios: list[Scenario] = Field(default_factory=list, max_length=6)
    recommendations: list[Recommendation] = Field(default_factory=list, max_length=15)
    decisions: list[str] = Field(default_factory=list, max_length=10)
    risks: list[Risk] = Field(default_factory=list, max_length=20)
    reviewed: bool = False  # relu par une personne du groupe

    @model_validator(mode="after")
    def complete_scores(self):
        ids = {c.id for c in self.criteria}
        for segment in self.segments:
            if set(segment.scores) != ids or not all(1 <= s <= 5 for s in segment.scores.values()):
                raise ValueError(f"« {segment.name} » doit avoir une note de 1 à 5 pour chaque critère")
        if self.segments and not sum(c.weight for c in self.criteria):
            raise ValueError("au moins un critère doit avoir un poids")
        return self


def fact_ref(fact: dict[str, Any]) -> str:
    return f"{fact['subject']}|{fact['metric']}"


def ranking(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    """Segments du mieux au moins bien noté ; note = moyenne pondérée sur 5."""
    weights = {c["id"]: c["weight"] for c in analysis.get("criteria", [])}
    total = sum(weights.values())
    rows = [{**s, "total": round(sum(weights[c] * v for c, v in s["scores"].items()) / total, 2)}
            for s in analysis.get("segments", [])]
    return sorted(rows, key=lambda s: -s["total"])


def scenario_volumes(analysis: dict[str, Any], facts: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Volume de chaque scénario, à partir des ventes observées ramenées à douze mois."""
    base = analysis.get("scenario_base")
    fact = base and next((f for f in facts if fact_ref(f) == base["fact"] and f["unit"]), None)
    if not fact:
        return None
    yearly = float(fact["value"]) * 12 / base["months"]
    return {"fact": fact, "yearly": round(yearly), "target": base["target"], "label": base["label"],
            "months": base["months"],
            "scenarios": [{**s, "volume": round(yearly * (1 + s["growth"] / 100), -1)}
                          for s in analysis.get("scenarios", [])]}
