# Couche Intelligence (membre 4) — tendances et SWOT LLM

## Objectif

La couche Intelligence transforme les données traitées en analyses utilisables :
- tendances hebdomadaires et évolution des mots-clés (I1–I4) ;
- SWOT proposé par un modèle de langage (LLM) à partir d'articles associés à un concurrent.

Les données chiffrées sont calculées en Python, **pas par le LLM**.
Le LLM est optionnel. Aucune clé API n'est enregistrée dans le dépôt.

## Fonctions et format

`keyword_trends_by_week(docs)` : `{"2026-W50": {"IA": 2}}`.

`complete_weekly_trends(trends)` : ajoute les semaines et mots-clés absents avec 0,
y compris au passage de l'année ISO.

`weekly_trend_changes(trends, stable_threshold_pct=20.0)` :
pour chaque mot-clé et chaque semaine :
`count`, `previous_count`, `change`, `pct_change`, `status`.
Les statuts sont `initial`, `nouveau` (après zéro), `hausse`, `baisse` et `stable`.
La variation en pourcentage vaut `None` si la référence est nulle.
Le seuil 20 % est **une proposition à valider en équipe**.

`generate_competitor_swot(competitor, documents)` produit :
- les quatre catégories `strengths`, `weaknesses`, `opportunities`, `threats` ;
- pour chaque observation, une phrase et des `source_ids` ;
- un dictionnaire des titres et URLs des sources ;
- `requires_human_review: true`.

Les références de sources sont vérifiées **structurellement** ; cela ne prouve
pas que l'analyse du LLM soit vraie. Toute proposition doit être relue.

## Tests (sans accès Internet ni modèle)

Depuis la racine du projet :

```powershell
python -m pytest tests/test_intelligence.py tests/test_intelligence_trends.py tests/test_llm_swot.py -q
python -m pytest
```

## Essai avec un LLM local (facultatif)

Installer Ollama : https://ollama.com/. Puis :

```powershell
ollama pull llama3.2:1b
```

Le serveur doit écouter sur `http://127.0.0.1:11434`.

```python
from src.intelligence.llm_swot import EvidenceDocument, generate_competitor_swot

doc = EvidenceDocument(
    id="exemple-1",
    url="https://example.org/article",
    title="Exemple fictif",
    content="La société Acme annonce une batterie plus durable.",
    competitor="Acme",
)
print(generate_competitor_swot("Acme", [doc]))
```

Il s'agit de données **fictives**, uniquement pour démonstration.

## Intégration restante avec le groupe

- Membre 1 : exposer la lecture des `ProcessedBundle` depuis `src/storage/database.py`.
- Membre 5 : convenir des formats d'affichage des tendances et de SWOT.
- Accord du groupe nécessaire avant toute modification de `src/common/models.py`
  ou `src/pipeline.py` ; ces fichiers n'ont pas été modifiés ici.
- Aucune exécution avec le véritable serveur Ollama n'est garantie par les tests simulés.
- Les besoins I7-I11 et le branchement final à la page ne sont pas couverts par cette PR.

## Captures utiles pour la soutenance

1. Fonctions `complete_weekly_trends` et `weekly_trend_changes`.
2. Résultat de `python -m pytest` dans VS Code.
3. Exemple de SWOT avec identifiants et URLs des preuves (Ollama réellement démarré).
4. Pull Request validée et intégration testée dans le projet commun.


## Analyse complète des données traitées (I7-I16)

Le module `src/intelligence/report.py` consomme directement les
`ProcessedBundle` (ou leurs dictionnaires `model_dump(mode="json")`)
retournés par `run_pipeline()`. Il produit, sans changer le pipeline partagé :

- `weekly_keyword_counts` : nombres de mentions par semaine ;
- `weekly_keyword_changes` : semaines manquantes, variation et statut ;
- `competitors` : profils de concurrents (nombre de documents, mots-clés,
  thèmes, dernière publication, prix par devise, références des sources) ;
- `swot_by_competitor` : signaux par règles simples, appuyés par des sources.

Pour un concurrent donné, le module `src/intelligence/competitors.py`
propose également `llm_swot_from_bundles(...)`, qui demande au modèle local
un SWOT structuré. Les documents ne sont pas envoyés à un service distant.

**Démo recommandée pour la réunion :**

```powershell
python -m pytest
python -m src.intelligence.demo
```

La deuxième commande exécute le pipeline **en mode dry-run** sur les données
fictives de `data/samples/sample_raw.json`, puis affiche les résultats
Intelligence au format JSON. Ne pas présenter ces données comme des informations
réelles sur des concurrents.

Pour une démonstration facultative du véritable LLM local, démarrer Ollama,
télécharger `llama3.2:1b`, puis exécuter :

```powershell
python -m src.intelligence.demo --llm
```

Si Ollama est absent, le démonstrateur affichera une erreur pour cette section
sans empêcher les analyses quantitatives.

**À intégrer avec la Présentation :** Membre 5 peut importer
`from src.intelligence.report import analyze_processed_bundles`
et appeler cette fonction sur le résultat de `run_pipeline(...)`.
L'intégration à l'application Streamlit n'est pas effectuée dans cette branche,
car `src/presentation/app.py` est un fichier du membre 5.

**Limites :** Les catégories SWOT suggérées à partir de mots-clés sont seulement
des hypothèses à confirmer par lecture des articles. Le LLM valide la présence
d'identifiants de sources, pas la véracité sémantique de chaque conclusion.
Les tests logiciels ne remplacent pas un essai avec Ollama réel ni une
démonstration commune dans Streamlit.

## Interface graphique indépendante pour la soutenance

Sans modifier le code de la Présentation (membre 5), le membre 4 peut afficher
les graphiques de mots-clés, les profils de concurrents, les prix et les SWOT :

```powershell
python -m streamlit run src/intelligence/demo_app.py
```

La page utilise le jeu de données fictif fourni et fonctionne sans LLM.
Le bouton « Générer la SWOT avec le LLM » requiert un véritable serveur Ollama.
Pour le projet complet, le membre 5 peut réutiliser `analyze_processed_bundles`
dans l'interface principale après accord du groupe.

## Jeu fictif enrichi pour les captures

La page `demo_app.py` ouvre désormais par défaut « Exemple enrichi
(recommandé) ». Il contient **deux entreprises fictives**, **quatre semaines**,
des évolutions visibles et des signaux de SWOT associés à des références.
Le mode « Exemple original du pipeline » conserve l'échantillon fourni par
le groupe pour vérifier le fonctionnement du vrai pipeline. Les deux sont
explicitement étiquetés comme fictifs : les URLs `example.org` ne prouvent
aucun fait réel.

Après une modification publiée sur GitHub, sur le PC Windows : arrêter
Streamlit avec Ctrl+C dans le terminal, lancer `git pull`, puis relancer
`python -m streamlit run src/intelligence/demo_app.py`.

## Modèle local utilisé sur le PC de démonstration

Le modèle **`llama3.2:1b`** (environ 1,3 Go sur disque) a été téléchargé
et son exécution dans le terminal Ollama a été confirmée. La fonction
`ollama_generate` utilise ce modèle par défaut pour le bouton de SWOT.

Après installation du modèle, ouvrir le tableau de bord :

```powershell
python -m streamlit run src/intelligence/demo_app.py
```

Choisir un concurrent et cliquer **« Générer la SWOT avec le LLM »**.
Si le petit modèle ne renvoie pas les quatre catégories attendues, le programme
signale une erreur : cela ne signifie pas que les tests unitaires ont échoué.
La génération réelle de SWOT doit être testée et vérifiée humainement.

## Présentation des résultats LLM (mode prudent)

Le modèle local propose une catégorie SWOT et cite des identifiants de documents.
L'interface présente **en priorité le texte exact** du document cité, plutôt
que de reprendre l'interprétation libre, potentiellement inventée, du LLM.
La proposition originale reste consultable dans un panneau replié, explicitement
marqué « non vérifiée ». Un identifiant de source valide ne prouve pas que
l'interprétation ou la catégorie SWOT soit correcte. Pour la soutenance, bien
préciser que les articles et entreprises de la démonstration sont fictifs.

## Contrôle complémentaire des catégories SWOT

Un petit LLM peut placer « innovation » dans *Faiblesses* ou une hausse de prix
sous *Forces*. La démo applique désormais un **filtre conservateur par termes
explicites** à chaque extrait, élimine les références sans correspondance
à la catégorie et déduplique par couple (catégorie, document). Les textes
originaux sont prioritaires ; l'interprétation libre reste masquée.

**Attention :** ce filtre n'est pas une validation sémantique et peut écarter
ou accepter des cas ambigus. Il ne remplace pas une revue humaine.
