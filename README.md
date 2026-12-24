# Radar Marché : veille concurrentielle

Application de veille concurrentielle pour n'importe quel marché (projet de groupe). Elle recherche des articles, rassemble des faits sourcés, analyse les concurrents et produit un rapport en 10 parties. Les véhicules électriques au Maroc sont fournis comme exemple.

## Ce que fait l'application

- **Recherches** par domaine, en français, anglais et arabe : mots-clés, concurrents, pays et période. Chaque recherche est enregistrée, on peut la relancer et voir ce qui a changé.
- **Faits sourcés** : ventes, prix, caractéristiques, avec la source, la date et le niveau de confiance.
- **Analyse** : tendances, thèmes, ton des articles et SWOT.
- **Opportunités** : notes par segment, scénarios, risques et recommandations.
- **Rapport en 10 parties**, à l'écran et en PDF, avec un registre des sources.
- **Agent de recherche** : il essaie les requêtes, compte les articles pertinents et propose des corrections. L'utilisateur décide de les appliquer.
- **Agent de rapport** : il rédige une synthèse et cite la source de chaque phrase. Une phrase sans source, ou avec un chiffre absent de sa source, est refusée.

Le contrôle automatique vérifie les chiffres et les noms, pas le sens : une personne doit relire la synthèse.

## Installation

Il faut Python 3.12 et Node.js 20 ou plus. Le guide pas à pas, pour Windows, Mac et Linux, est dans [INSTALLATION.md](INSTALLATION.md). En bref :

    python -m venv .venv
    # Windows (PowerShell) : .venv\Scripts\Activate.ps1
    # Linux / macOS        : source .venv/bin/activate
    pip install -r requirements.txt
    cd frontend
    npm ci
    npm run build

Sous Windows, si PowerShell bloque `npm`, utiliser `npm.cmd`.

## Lancement

Deux terminaux, ouverts à la racine du projet :

    # 1. API (Python, environnement activé)
    python -m uvicorn src.presentation.api:app --port 8000
    # 2. Site
    cd frontend
    npm start

Ouvrir ensuite http://localhost:3000. Pour voir l'exemple : **Projets**, puis **Partir d'un modèle**. Il faut lancer une collecte et ouvrir **Analyser** avant d'afficher le rapport.

### Agents IA (optionnel)

Les agents utilisent un modèle local, gratuit et sans clé, avec [Ollama](https://ollama.com/download) :

    ollama pull llama3.2

Ouvrir ensuite la page **Agents IA**. Sans Ollama, l'application marche : l'agent de recherche suit des règles fixes, et le rapport s'affiche sans synthèse rédigée.

### Tests et ligne de commande

    python -m pytest
    python -m src.pipeline

## Équipe (5 membres)

| Membre | Partie(s) | Dossier(s) |
|---|---|---|
| Salma Ballito | External Data Sources + Data Storage | src/sources, src/storage |
| Doha Derraz | Data Acquisition | src/acquisition |
| Houda Wissadene | Data Processing | src/processing |
| Ikhlass Chahbi | Intelligence | src/intelligence |
| Walid El Gueddari | Presentation | src/presentation, frontend |

Les agents IA sont dans `src/agents`.

Branches : `feature/<partie>-<tache>`. Tests et documentation : partagés entre tous.

Voir [l'architecture](docs/architecture.md) et [les règles de contribution](CONTRIBUTING.md).
