# Règles Git du groupe

- `main` : version stable. `develop` : intégration. `feature/<couche>-<tache>` : travail en cours.
- Jamais de push direct sur `main` ou `develop` : toujours une Pull Request relue par un autre membre.

## Première fois

    git clone <URL_DU_DEPOT>
    cd veille-concurrentielle
    git switch develop

## Pour chaque tâche

    git switch develop
    git pull
    git switch -c feature/processing-nettoyage
    # ... travailler ...
    python -m pytest
    git status
    git add <fichiers>
    git commit -m "processing: supprime les balises HTML"
    git push -u origin feature/processing-nettoyage

Puis ouvrir sur GitHub une Pull Request **vers `develop`**.

## En cas de conflit

    git switch feature/ma-branche
    git fetch origin
    git merge origin/develop
    # corriger les fichiers marqués, puis :
    git add <fichiers>
    git commit
    git push
