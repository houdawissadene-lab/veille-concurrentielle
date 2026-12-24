"""Règles d'alerte de la couche Présentation.

Les variations (absolue, en %, statut) sont calculées par la couche Intelligence
(`weekly_keyword_changes`). Ici on ne fait que les comparer aux seuils choisis
par l'utilisateur, sans nouveau calcul d'analyse.
"""
import logging
from dataclasses import asdict, dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

LEVELS = ("baisse", "variation", "opportunite")
LEVEL_LABELS = {
    "baisse": "Baisse",
    "variation": "Variation anormale",
    "opportunite": "Opportunité",
}


@dataclass
class AlertRules:
    """Seuils paramétrables par l'utilisateur."""
    threshold_pct: float = 10.0      # variation minimale en valeur absolue (%)
    min_count: int = 1               # mentions minimales pour une alerte « nouveau »
    enabled_levels: tuple[str, ...] = field(default=LEVELS)

    def __post_init__(self):
        if self.threshold_pct < 0:
            raise ValueError("Le seuil de variation doit être positif ou nul")
        unknown = set(self.enabled_levels) - set(LEVELS)
        if unknown:
            raise ValueError(f"Niveaux d'alerte inconnus : {', '.join(sorted(unknown))}")


@dataclass
class Alert:
    id: str
    level: str
    label: str
    week: str
    keyword: str
    message: str
    count: int
    previous_count: int | None
    pct_change: float | None


def evaluate_alerts(weekly_changes: dict[str, dict[str, dict[str, Any]]],
                    rules: AlertRules | None = None, week: str | None = None) -> list[Alert]:
    """Alertes d'une semaine (par défaut la dernière), les plus fortes variations d'abord.

    Passer `week` = dernière semaine terminée pour ne pas alerter sur une semaine en cours.
    """
    rules = rules or AlertRules()
    if not weekly_changes:
        return []
    week = week or max(weekly_changes)
    if week not in weekly_changes:
        return []
    alerts: list[Alert] = []
    for keyword, c in weekly_changes[week].items():
        level = _level_for(c, rules)
        if level is None or level not in rules.enabled_levels:
            continue
        alerts.append(Alert(
            id=f"{week}:{keyword}:{level}",
            level=level,
            label=LEVEL_LABELS[level],
            week=week,
            keyword=keyword,
            message=_message(level, keyword, c),
            count=c["count"],
            previous_count=c.get("previous_count"),
            pct_change=c.get("pct_change"),
        ))
    alerts.sort(key=lambda a: (LEVELS.index(a.level), -abs(a.pct_change or 0)))
    logger.info("%d alerte(s) pour %s (seuil %s %%)", len(alerts), week, rules.threshold_pct)
    return alerts


def _level_for(c: dict[str, Any], rules: AlertRules) -> str | None:
    status, pct = c.get("status"), c.get("pct_change")
    if status == "nouveau":
        return "opportunite" if c.get("count", 0) >= rules.min_count else None
    if pct is None or abs(pct) < rules.threshold_pct:
        return None
    return "baisse" if pct < 0 else "variation"


def _message(level: str, keyword: str, c: dict[str, Any]) -> str:
    if level == "opportunite":
        return f"« {keyword} » apparaît : {c['count']} mention(s) cette semaine, aucune la semaine précédente."
    pct = c["pct_change"]
    sign = "+" if pct > 0 else ""
    return (f"« {keyword} » : {c['previous_count']} → {c['count']} mention(s) "
            f"({sign}{pct:.0f} %).")


def alerts_to_dicts(alerts: list[Alert]) -> list[dict[str, Any]]:
    return [asdict(a) for a in alerts]
