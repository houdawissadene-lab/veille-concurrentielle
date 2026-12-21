# Veille concurrentielle (projet de groupe, sans thème imposé)

## Installation (Python 3.10 ou plus)

    python -m venv .venv
    # Windows (PowerShell) : .venv\Scripts\Activate.ps1
    # Linux / macOS        : source .venv/bin/activate
    pip install -r requirements.txt

## Lancement

    python -m pytest
    python -m src.pipeline
    python -m streamlit run src/presentation/app.py

Interface Next.js (couche Présentation) : deux terminaux.

    # 1. API (Python)
    uvicorn src.presentation.api:app --reload --port 8000
    # 2. Frontend (Node.js 20 ou plus)
    cd frontend
    npm install
    npm run dev

Puis ouvrir http://localhost:3000. Pour une autre adresse d'API : variable `NEXT_PUBLIC_API_URL`.

Si Python ne trouve pas `src`, définir `PYTHONPATH=.` (PowerShell : `$env:PYTHONPATH="."`).

## Équipe (5 membres)

| Membre | Partie(s) | Dossier(s) |
|---|---|---|
| 1 : ______ | External Data Sources + Data Storage | src/sources, src/storage |
| 2 : ______ | Data Acquisition | src/acquisition |
| 3 : ______ | Data Processing | src/processing |
| 4 : ______ | Intelligence | src/intelligence |
| 5 : ______ | Presentation | src/presentation |

Branches : `feature/<partie>-<tache>`. Tests et documentation : partagés entre tous.

Voir `docs/architecture.md`, `docs/outils.md` et `CONTRIBUTING.md`.
