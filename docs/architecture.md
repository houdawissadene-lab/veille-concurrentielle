# Architecture

Flux : Sources -> Acquisition -> Storage (brut) -> Processing -> Storage (traité) -> Intelligence -> Presentation

| Couche | Reçoit | Fournit | Premières tâches |
|---|---|---|---|
| Sources | sources.json | list[Source] | valider les URL, ajouter des types de sources |
| Storage | RawDocument, CleanDocument | les mêmes objets | historique, recherche par date |
| Acquisition | Source | list[RawDocument] | gestion des erreurs, crawling, scraping, API |
| Processing | list[RawDocument] | list[CleanDocument] | langue, NLP, classification |
| Intelligence | list[CleanDocument] | résultats d'analyse | tendances dans le temps, concurrents, SWOT |
| Presentation | résultats et documents | interface | filtres, alertes, rapports |

Les formats sont définis dans `src/common/models.py`. `src/pipeline.py` relie les couches.
Ces deux fichiers sont communs : toute modification se décide en groupe.
Respecter les conditions d'utilisation et le robots.txt des sites collectés.
