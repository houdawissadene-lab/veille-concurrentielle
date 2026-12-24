"""Couche 5 - Intelligence : analyses (tendances, concurrents, SWOT...)."""
from collections import Counter
from datetime import date, datetime, timedelta

from src.common.models import CleanDocument


def keyword_trends(docs: list[CleanDocument]) -> dict[str, int]:
    return dict(Counter(k for d in docs for k in d.keywords).most_common())


def week_of(published: str) -> str | None:
    """Convertit une date ISO en semaine ISO (ex. 2026-W51)."""
    try:
        d = datetime.fromisoformat(published)
    except (TypeError, ValueError):
        return None
    year, week, _ = d.isocalendar()
    return f"{year}-W{week:02d}"


def keyword_trends_by_week(docs: list[CleanDocument]) -> dict[str, dict[str, int]]:
    """Compte les documents par mot-clé et par semaine ISO."""
    result: dict[str, dict[str, int]] = {}
    for doc in docs:
        week = week_of(doc.published)
        if week is None:
            continue
        counts = result.setdefault(week, {})
        for keyword in doc.keywords:
            counts[keyword] = counts.get(keyword, 0) + 1
    return dict(sorted(result.items()))


def complete_weekly_trends(trends: dict[str, dict[str, int]]) -> dict[str, dict[str, int]]:
    """I2 : complète les semaines manquantes et met les occurrences absentes à zéro."""
    if not trends:
        return {}
    monday_dates = []
    keywords = set()
    for label, counts in trends.items():
        year, week = label.split("-W")
        monday_dates.append(date.fromisocalendar(int(year), int(week), 1))
        keywords.update(counts)
    start, stop = min(monday_dates), max(monday_dates)
    completed = {}
    day = start
    while day <= stop:
        year, week, _ = day.isocalendar()
        label = f"{year}-W{week:02d}"
        completed[label] = {
            keyword: trends.get(label, {}).get(keyword, 0)
            for keyword in sorted(keywords)
        }
        day += timedelta(days=7)
    return completed


def weekly_trend_changes(
    trends: dict[str, dict[str, int]], stable_threshold_pct: float = 20.0,
) -> dict[str, dict[str, dict]]:
    """I3/I4 : variation absolue, variation en % et statut par mot-clé.

    Première semaine : 'initial'. Pour un point de départ à zéro,
    pct_change vaut None car la variation en % est indéfinie.
    Le seuil de stabilité est configurable (20 % par défaut, à valider en groupe).
    """
    if stable_threshold_pct < 0:
        raise ValueError("Le seuil de stabilité doit être positif ou nul")
    completed = complete_weekly_trends(trends)
    result: dict[str, dict[str, dict]] = {}
    previous = None
    for week, counts in completed.items():
        row = {}
        for keyword, count in counts.items():
            before = None if previous is None else previous[keyword]
            delta = None if before is None else count - before
            pct = None if before in (None, 0) else 100 * delta / before
            if before is None:
                status = "initial"
            elif count == before:
                status = "stable"
            elif before == 0:
                status = "nouveau"
            elif abs(pct) <= stable_threshold_pct:
                status = "stable"
            else:
                status = "hausse" if delta > 0 else "baisse"
            row[keyword] = {
                "count": count,
                "previous_count": before,
                "change": delta,
                "pct_change": pct,
                "status": status,
            }
        result[week] = row
        previous = counts
    return result
