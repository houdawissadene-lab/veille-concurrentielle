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

Recherches par domaine : `src/sources/strategy.py`, avec les modèles de projet dans `data/modeles/`.
Publications scientifiques : `src/acquisition/arxiv.py`, par l'API officielle d'arXiv. Son robots.txt vise les robots qui parcourent le site ; l'API a ses propres [conditions](https://info.arxiv.org/help/api/tou.html).
Journal des collectes : `src/presentation/run_log.py`. Faits sourcés : `src/intelligence/facts.py`, enregistrés dans le projet.
Agents IA : `src/agents/`. L'agent de recherche (`search_agent.py`) propose, essaie, mesure et corrige les requêtes. L'agent de rapport (`report_agent.py`) rédige, et `evidence.py` refuse toute phrase que sa source ne soutient pas. Le modèle local passe par `ollama.py`. `src/presentation/agent_jobs.py` lance un agent à la fois par projet.

Opportunités et scénarios : `src/intelligence/opportunities.py`. Rapport en 10 parties : `src/presentation/ci_report.py`, avec les réglages propres à chaque marché dans `src/presentation/report_settings.py`.

Les formats sont définis dans `src/common/models.py`. `src/pipeline.py` relie les couches.
Ces deux fichiers sont communs : toute modification se décide en groupe.
Respecter les conditions d'utilisation et le robots.txt des sites collectés.
