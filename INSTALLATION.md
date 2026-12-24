# Radar Marché : installer et lancer l'application

Comptez une quinzaine de minutes la première fois. Aucun compte, aucune clé et aucune base de données ne sont nécessaires. Il faut une connexion Internet pour installer et pour collecter des articles.

## 1. Installer les deux logiciels nécessaires

- **Python 3.12** : https://www.python.org/downloads/ (sous Windows, cochez « Add python.exe to PATH » pendant l'installation).
- **Node.js, version LTS** : https://nodejs.org/

Décompressez ensuite le ZIP, par exemple dans vos Documents. N'ouvrez pas l'application directement depuis le ZIP.

## 2. Installer l'application (une seule fois)

Ouvrez un terminal dans le dossier `radar-marche`. Sous Windows 11 : clic droit dans le dossier, puis « Ouvrir dans le Terminal ». Copiez les commandes une par une.

**Windows**

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    cd frontend
    npm.cmd ci
    npm.cmd run build
    cd ..

**Mac ou Linux**

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    cd frontend
    npm ci
    npm run build
    cd ..

## 3. (Optionnel) Activer les stockages Docker locaux

Pour tester PostgreSQL, MongoDB et le Data Lake SeaweedFS en local :

    docker compose up -d

Copiez `.env.example` vers `.env` à la racine du projet. Sous PowerShell :

    Copy-Item .env.example .env

Les ports utilisés sont PostgreSQL `5433`, MongoDB `27017` et SeaweedFS S3 `8333`.
Pour vérifier les conteneurs :

    docker compose ps

Pour arrêter les services sans supprimer les données :

    docker compose stop

Pour supprimer aussi les volumes et donc les données locales (attention, opération destructive) :

    docker compose down -v

Sans fichier `.env`, ou si MongoDB ou PostgreSQL ne répond pas, Radar Marché utilise son stockage JSON local. Les deux stockages sont séparés : les projets créés dans l'un n'apparaissent pas dans l'autre, mais ils ne sont pas supprimés. Ne publiez jamais le fichier `.env`.

## 4. Lancer l'application (à chaque utilisation)

Il faut **deux terminaux**, tous les deux ouverts dans le dossier `radar-marche` et laissés ouverts.

| | Windows | Mac ou Linux |
|---|---|---|
| Terminal 1 | `.venv\Scripts\python -m uvicorn src.presentation.api:app --port 8000` | `.venv/bin/python -m uvicorn src.presentation.api:app --port 8000` |
| Terminal 2 | `cd frontend` puis `npm.cmd start` | `cd frontend` puis `npm start` |

Ouvrez ensuite http://localhost:3000 dans votre navigateur. Pour arrêter, appuyez sur Ctrl + C dans chaque terminal.

## 5. Utiliser l'application

1. **Projets** : créez un projet.
2. **Configurer** : choisissez vos mots-clés et vos concurrents, et laissez « rss » coché.
3. **Collecter** : lancez une collecte. Elle dure en général d'une à trois minutes.
4. **Analyser** : lisez le résumé, les tendances, les thèmes et le SWOT. Le bouton « Démo (fictive) » montre des données d'exemple inventées.
5. **Rapporter** : lisez ou téléchargez le rapport de veille en 10 parties. Chaque numéro entre crochets renvoie à sa source.

L'application marche pour n'importe quel marché. Pour un nouveau marché :

1. Créez un projet avec ses mots-clés et ses concurrents.
2. Dans **Configurer**, cliquez sur **Préparer les domaines**, puis choisissez l'édition de Google News et le nom du pays.
3. Dans **Rapport de ce marché**, en bas de la même page, indiquez les caractéristiques à comparer (poids, durée, taille…). C'est optionnel.
4. Saisissez vos faits et vos notes. Tant qu'une donnée manque, le rapport écrit « Donnée manquante ».

Les véhicules électriques au Maroc sont un exemple déjà rempli : utilisez **Projets > Partir d'un modèle** : les recherches par domaine (français, anglais, arabe) et 75 premiers faits sourcés et une première analyse des segments sont déjà prêts. Une collecte prend alors environ deux minutes.

- **Agents IA** (optionnel) : voir la partie 6.
- **Journal** : dans **Collecter**, ouvrez une collecte pour voir ses recherches exactes, les relancer et voir ce qui a changé.
- **Faits sourcés** : les chiffres (ventes, prix, autonomie, bornes) se saisissent ou s'importent en CSV. Relisez chaque fait avec sa source avant de cocher « Relu ». Pour connaître les colonnes attendues, exportez d'abord le CSV.
- **Opportunités** : notez chaque segment de 1 à 5, changez les poids, les scénarios, les recommandations et les risques. Le classement et le rapport suivent après **Enregistrer**. Les notes du modèle sont des propositions : discutez-les en groupe.

Chaque étape s'ouvre quand la précédente est terminée. Vos données restent sur votre ordinateur, dans `data/local` (ou dans Docker si vous avez suivi l'étape 3).

## 6. (Optionnel) Activer les agents IA

Les agents utilisent un modèle qui tourne sur votre ordinateur avec Ollama : c'est gratuit et sans clé. Sans Ollama, le reste de l'application marche normalement, et l'agent de recherche suit des règles fixes.

1. Installez Ollama : https://ollama.com/download
2. Dans un terminal, téléchargez le modèle conseillé (environ 2 Go) :

       ollama pull llama3.2

3. Ouvrez la page **Agents IA** de l'application.

Le modèle plus léger `llama3.2:1b` (environ 1,3 Go) marche aussi, mais il recopie souvent les faits au lieu de rédiger.

- **Agent de recherche** : il propose des mots par domaine et par langue, lance la vraie recherche dans Google News, mesure les articles pertinents et corrige. Il ne change vos réglages que si vous cliquez sur **Utiliser ces recherches**. Relisez surtout les traductions.
- **Agent de rapport** : il rédige une courte synthèse en tête des parties du rapport, à partir de vos faits et des articles collectés. Chaque phrase cite sa source. Une phrase sans source réelle, ou avec un chiffre ou un nom absent de sa source, est refusée et affichée avec la raison. Si un fait change, les phrases qui le citent disparaissent du rapport.

Le contrôle vérifie les chiffres, les noms et les mots, pas le sens exact : relisez chaque phrase avant de rendre le rapport. Sans carte graphique, comptez quelques minutes par agent.

## 7. En cas de problème

- **Le PDF écrit « [texte en arabe] »** : relancez l'installation des modules Python de l'étape 2, il en manque un (`uharfbuzz`).
- **« python » ou « npm » est introuvable** : le logiciel n'est pas installé, ou le terminal était déjà ouvert pendant l'installation. Fermez-le et rouvrez-le.
- **Le site s'ouvre mais ne trouve pas l'API** : vérifiez que le terminal 1 est toujours ouvert et n'affiche pas d'erreur.
- **« Port already in use »** : une autre copie de l'application tourne déjà. Fermez ses terminaux.
- **« GDELT ne répond pas »** : ce service gratuit est souvent saturé. Google News prend le relais automatiquement.

Les articles viennent du [projet GDELT](https://www.gdeltproject.org/), de Google News, d'[arXiv](https://arxiv.org/) (publications scientifiques) et de flux RSS de médias. Les thèmes et le ton sont calculés à partir des titres : vérifiez-les avant toute décision.
