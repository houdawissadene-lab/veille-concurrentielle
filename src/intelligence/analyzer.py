"""Couche 5 - Intelligence : analyses (tendances, concurrents, SWOT...)."""
from collections import Counter

from src.common.models import CleanDocument


def keyword_trends(docs: list[CleanDocument]) -> dict[str, int]:
    return dict(Counter(k for d in docs for k in d.keywords).most_common())
