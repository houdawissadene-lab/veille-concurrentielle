"""Données FICTIVES riches pour présenter la couche Intelligence.

Ce module ne remplace pas le pipeline ni les données du groupe.
Il génère des bundles au format habituel pour une démo pédagogique.
"""
from datetime import date, datetime, timezone
from typing import Any


def make_demo_bundles() -> list[dict[str, Any]]:
    """Deux entreprises fictives, quatre semaines et des signaux SWOT sourcés."""
    # Les dates sont les lundis des semaines ISO 2026-W48 à W51.
    weekly = [
        ("2026-11-23", {
            "AtlasTech": [("innovation", "Lancement d'une innovation qualité", 150),
                          ("cloud", "Innovation cloud et performance", 148)],
            "NovaData": [("cloud", "Lancement de service cloud", 120)],
        }),
        ("2026-11-30", {
            "AtlasTech": [("innovation", "Une innovation produit améliore la qualité", 155),
                          ("cloud", "Expansion du service cloud", 152),
                          ("pricing", "Un problème de prix est signalé", 160)],
            "NovaData": [("cloud", "Expansion du marché cloud", 121),
                         ("pricing", "Concurrence accrue dans les prix", 119)],
        }),
        ("2026-12-07", {
            "AtlasTech": [("cloud", "Une pénurie freine le cloud", 161)],
            "NovaData": [("innovation", "Innovation et amélioration de la performance", 124),
                         ("cloud", "Croissance de la demande cloud", 125)],
        }),
        ("2026-12-14", {
            "AtlasTech": [("innovation", "Innovation majeure et performance", 158),
                          ("innovation", "Qualité améliorée grâce à une innovation", 159),
                          ("cloud", "Expansion cloud vers de nouveaux marchés", 162),
                          ("pricing", "Risque de hausse des prix", 164)],
            "NovaData": [("pricing", "Réglementation sur les tarifs", 128)],
        }),
    ]
    bundles = []
    sequence = 0
    for monday, competitors in weekly:
        for competitor, items in competitors.items():
            for keyword, body, price in items:
                sequence += 1
                record_id = f"demo-{sequence:03d}"
                published = f"{monday}T09:00:00+00:00"
                url = f"https://example.org/fictional/{record_id}"
                bundles.append({
                    "record_id": record_id,
                    "watch_id": "demo_fictif",
                    "competitor": competitor,
                    "source_name": "Source de démonstration fictive",
                    "source_url": url,
                    "published_at": published,
                    "topics": ["Innovation produit"] if keyword == "innovation" else
                              ["Stratégie de prix"] if keyword == "pricing" else
                              ["Marché cloud"],
                    "price": price,
                    "currency": "EUR",
                    "document_record": {
                        "record_id": record_id,
                        "competitor": competitor,
                        "source_name": "Source de démonstration fictive",
                        "source_url": url,
                        "title": f"{competitor} — {body}",
                        "clean_text": body,
                        "published_at": published,
                        "keywords_found": [keyword],
                    },
                })
    return bundles
