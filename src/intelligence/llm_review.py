"""Filtrage conservateur des propositions SWOT avant affichage.

N'est PAS une vérification sémantique : utilise des mots clés observables
dans les textes, rejette les suggestions sans correspondance et déduplique.
"""
from __future__ import annotations

from src.intelligence.competitors import SWOT_TOPIC_RULES


def review_llm_categories(swot: dict, source_text_by_id: dict[str, str]) -> tuple[dict, int]:
    """Garde une citation dans une catégorie uniquement si le texte la soutient
    au moins au niveau des règles explicites. Une citation ne compte qu'une fois
    par catégorie, même si le LLM la réutilise plusieurs fois.
    """
    filtered = {category: [] for category in SWOT_TOPIC_RULES}
    rejected = 0
    seen = set()
    for category, terms in SWOT_TOPIC_RULES.items():
        for finding in swot.get(category, []):
            for source_id in finding.get("source_ids", []):
                source = source_text_by_id.get(source_id, "")
                key = (category, source_id)
                if not source or not any(term.casefold() in source.casefold() for term in terms):
                    rejected += 1
                    continue
                if key in seen:
                    continue
                seen.add(key)
                filtered[category].append({
                    "source_id": source_id,
                    "source_text": source,
                    "llm_statement": finding.get("statement", ""),
                })
    return filtered, rejected
