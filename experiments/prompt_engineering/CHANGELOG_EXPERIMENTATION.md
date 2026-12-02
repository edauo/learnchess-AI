# Changelog de l’expérimentation

Travail du 19 novembre 2026.

## Créations

- `AUDIT_PROMPT_ENGINEERING.md` décrit les services et points d’intégration inspectés avant l’implémentation.
- `examples.py` contient douze exemples originaux et leurs contrastes dans dix catégories.
- `scenarios.py` définit vingt scénarios, les historiques et critères attendus.
- `selector.py` sélectionne les exemples de façon déterministe avec une préférence pour la diversité.
- `prompts.py` capture les constructeurs existants et prépare les quatre configurations.
- `fixtures.py` vérifie les positions et fige les données Stockfish et RAG.
- `fixtures.json` contient les données effectivement préparées et leurs empreintes.
- `runner.py` utilise les deux adaptateurs existants et conserve résultats, erreurs, usage et paramètres.
- `evaluation.py` fournit la grille humaine, l’import des notes et les statistiques.
- `viewer.py` génère les pages HTML de comparaison et de notation à l’aveugle.
- `__main__.py` et `__init__.py` donnent accès aux commandes du laboratoire.
- `tests/test_lab.py` vérifie les scénarios, exemples, prompts, sélecteur, adaptateurs, exports et métriques.
- `production_manifest.json` conserve les empreintes des 112 fichiers existants suivis.
- `campaign_plan.json` prépare les 480 cellules et les exemples sélectionnés.
- `results/integration_2026-11-19/` contient seize tentatives réelles, le plan de cet essai, les deux pages HTML, la correspondance privée de notation et les statistiques.
- `PROTOCOLE_EXPERIMENTAL.md`, `RESULTATS_COMPARATIFS.md`, `RECOMMANDATIONS_COACH.md` et `README.md` décrivent la méthode, les observations et les commandes.

## Vérifications

Les scénarios et exemples ont été validés avant les générations. Les tests du laboratoire ont fait apparaître une erreur d’échappement du JSON intégré dans le HTML et une erreur de simulation de la capture d’usage. Ces problèmes ont été corrigés et couverts par les tests.

Les 20 tests Python du laboratoire, les 97 tests Python et 8 tests JavaScript existants ont passé. Les empreintes des 112 fichiers de production suivis sont identiques à celles de l’audit. Le laboratoire ajoute uniquement ses propres fichiers sous `test/experiments/prompt_engineering/`.

Aucune technique expérimentale n’a été déployée dans le coach.

Le JSON des exports et la syntaxe du JavaScript HTML ont été vérifiés. La tentative de vérification visuelle sous Windows s’est arrêtée car l’outil ne pouvait pas déterminer l’URL du navigateur avec assez de confiance pour appliquer ses contrôles. Aucun parcours de clic complet dans un navigateur n’est donc annoncé comme validé.
