# Veille concurrentielle - guide du groupe

5 décembre 2026

## Le projet

Nous construisons une plateforme de veille concurrentielle, sans thème imposé : elle collecte des données du web, les traite, les analyse et présente les résultats. Le point de départ est un squelette dans `veille-concurrentielle-5-membres.zip`, à partager avec ce document.

| Étape pour l'utilisateur | État dans le squelette |
| --- | --- |
| 1. Définir l'objectif | Saisi et affiché, pas encore enregistré ni exploité |
| 2. Choisir les thèmes | Saisis et affichés, pas encore enregistrés ni exploités |
| 3. Saisir les mots-clés | Fonctionne |
| 4. Vérifier et lancer | Fonctionne |
| 5. Consulter les résultats | Tendances des mots-clés et liste des documents |

La collecte lit pour l'instant un flux RSS local fictif. Restent à développer : filtres, crawling, scraping, connecteurs API, NLP, SWOT, prévisions, alertes et rapports.

## Architecture et répartition

Les 6 couches sont réparties entre 5 membres : le membre 1 en prend deux, les plus simples au départ.

| Membre | Nom | Couche | Dossier | Premières tâches |
| --- | --- | --- | --- | --- |
| 1 |  | External Data Sources et Data Storage | `src/sources`, `src/storage` | Valider les sources, ajouter l'historique |
| 2 |  | Data Acquisition | `src/acquisition` | Gérer les erreurs, puis crawling, scraping, API |
| 3 |  | Data Processing | `src/processing` | Langue, NLP, classification |
| 4 |  | Intelligence | `src/intelligence` | Tendances dans le temps, concurrents, SWOT |
| 5 |  | Presentation | `src/presentation` | Filtres, alertes, rapports |

Les formats échangés (`src/common/models.py`) et l'assemblage (`src/pipeline.py`) sont communs : on ne les modifie qu'avec l'accord du groupe.

Flux des données :

    Sources externes -> Acquisition -> Stockage brut -> Traitement
    -> Stockage traité -> Intelligence -> Présentation

## Outils et technologies

| Besoin | Outil | Quand |
| --- | --- | --- |
| Langage | Python 3.10 ou plus | Dès maintenant |
| Base de données | SQLite | Dès maintenant |
| Collecte RSS | feedparser | Dès maintenant |
| Interface web | Streamlit | Dès maintenant |
| Tests | pytest | Dès maintenant |
| Travail en groupe | Git, GitHub, GitHub Actions | Dès maintenant |
| Éditeur (conseillé) | VS Code | Dès maintenant |
| Scraping et crawling | BeautifulSoup, Scrapy, Playwright | Plus tard, à décider |
| Traitement des données | pandas | Plus tard, à décider |
| NLP et classification | spaCy, scikit-learn | Plus tard, à décider |
| Prévisions | Prophet | Plus tard, à décider |
| Base plus grande | PostgreSQL | Plus tard, si SQLite ne suffit plus |

## Installation et dépôt Git

Chacun installe Git, Python et un éditeur, crée un compte GitHub, puis déclare son identité une fois :

```bash
git config --global user.name "Prénom Nom"
git config --global user.email "email@exemple.com"
```

### Création du dépôt (un seul membre)

1. Créer sur GitHub un dépôt vide nommé `veille-concurrentielle`, sans README.
2. Décompresser le zip, ouvrir un terminal dans le dossier et exécuter les commandes ci-dessous.
3. Inviter les 4 autres dans Settings → Collaborators.
4. Protéger `main` et `develop` : Pull Request obligatoire avec 1 approbation. Sur un compte gratuit, cela peut exiger un dépôt public.

```bash
git init -b main
git add .
git commit -m "Structure initiale du projet"
git remote add origin https://github.com/VOTRE_COMPTE/veille-concurrentielle.git
git push -u origin main
git switch -c develop
git push -u origin develop
```

### Installation (les 4 autres)

Accepter l'invitation, puis :

```bash
git clone https://github.com/VOTRE_COMPTE/veille-concurrentielle.git
cd veille-concurrentielle
git switch develop
python -m venv .venv
```

Activer l'environnement avec `.venv\Scripts\Activate.ps1` (Windows PowerShell) ou `source .venv/bin/activate` (Linux, macOS).

### Lancement (tous)

Le membre qui a créé le dépôt crée et active aussi son environnement avant ces commandes.

```bash
pip install -r requirements.txt
python -m pytest
python -m src.pipeline
python -m streamlit run src/presentation/app.py
```

Le squelette a été testé sous Linux, pas encore sous Windows ni sur GitHub.

## Règles de travail

Personne ne pousse directement sur `main` ou `develop` : chaque tâche passe par une Pull Request vers `develop`, relue par un autre membre. `main` ne reçoit que les versions stables.

```bash
git switch develop
git pull
git switch -c feature/processing-nettoyage
# ... travailler ...
python -m pytest
git status
git add <fichiers>
git commit -m "processing: supprime les balises HTML"
git push -u origin feature/processing-nettoyage
```

En cas de conflit, sur sa branche : `git fetch origin`, puis `git merge origin/develop`, corriger les fichiers, `git add`, `git commit`, `git push`.

Les tests et la documentation sont partagés. Aucun mot de passe ni clé dans le code. Respecter les conditions d'utilisation et le `robots.txt` des sites collectés.

## Première réunion

- [ ] Inscrire les 5 noms dans ce document et dans le `README.md`
- [ ] Choisir qui crée le dépôt GitHub
- [ ] Valider les formats de `models.py` avant de coder
- [ ] Choisir un vrai flux RSS autorisé et fixer la première échéance
