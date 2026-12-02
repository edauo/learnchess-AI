# Utiliser le laboratoire

Depuis le dossier `test`, utilisez l’environnement Python déjà installé.

```powershell
.venv\Scripts\python.exe -m experiments.prompt_engineering audit
.venv\Scripts\python.exe -m experiments.prompt_engineering plan
.venv\Scripts\python.exe -m experiments.prompt_engineering availability
```

Les résultats de l’essai limité réalisé sont dans `results/integration_2026-11-19/`.

- Ouvrir `comparison.html` pour choisir un scénario, lire les réponses côte à côte et consulter les exemples et métriques.
- Ouvrir `blind.html` pour noter sans les noms des modèles et configurations. Les notes sont conservées dans le stockage local du navigateur lorsqu’il est disponible.
- Exporter les notes avec le bouton prévu. Le fichier ne contient que les réponses dont les six critères sont renseignés.
- Importer ce fichier pour calculer les scores et comparaisons.

```powershell
.venv\Scripts\python.exe -m experiments.prompt_engineering score --output experiments/prompt_engineering/results/integration_2026-11-19 --ratings C:\chemin\ratings.json
.venv\Scripts\python.exe -m experiments.prompt_engineering stats --output experiments/prompt_engineering/results/integration_2026-11-19
```

L’import ne remplace pas un jeu de notes déjà importé. Conserver un autre dossier pour une autre évaluation ou un autre correcteur. La présente version de l’analyse utilise un jeu de notes par réponse.

Pour un nouvel essai limité explicite, utilisez un dossier vide.

```powershell
.venv\Scripts\python.exe -m experiments.prompt_engineering smoke --output experiments/prompt_engineering/results/nouvel_essai --allow-network
```

La campagne complète est préparée dans `campaign_plan.json`. Vérifiez la disponibilité des fournisseurs et leur tarification avant de confirmer son coût. La commande suivante déclenche les 480 cellules prévues et peut entraîner des frais selon les modèles configurés.

```powershell
.venv\Scripts\python.exe -m experiments.prompt_engineering campaign --output experiments/prompt_engineering/results/campagne_complete --allow-network --confirm-cost
```

Il est possible de préciser `--providers ollama` ou `--providers openrouter` pour une campagne de 240 cellules sur un fournisseur. Une interruption peut être reprise avec exactement les mêmes arguments. Les fichiers déjà enregistrés ne sont pas écrasés.

Le jeu de preuves fourni est figé. Pour préparer une autre version, Stockfish doit être accessible.

```powershell
.venv\Scripts\python.exe -m experiments.prompt_engineering prepare --output experiments/prompt_engineering/fixtures_v2.json
```

Les commandes `smoke`, `campaign`, `export`, `score` et `stats` acceptent `--fixtures` pour choisir ce fichier. La commande `export` reconstruit les deux HTML et les statistiques après ajout de résultats.

```powershell
.venv\Scripts\python.exe -m unittest discover -s experiments/prompt_engineering/tests -q
```

Les tests du laboratoire utilisent des fournisseurs simulés et ne génèrent aucun appel payant. Les essais réels nécessitent `--allow-network`. Les modèles et secrets sont lus à travers le chargement existant de la configuration, dans le processus de laboratoire.

La comparaison à l’aveugle exige de distribuer uniquement `blind.html`. Conserver `comparison.html`, `review_key.json`, les statistiques et les réponses identifiées hors de la vue du correcteur jusqu’à la fin de la notation.

## Configuration E en deux passes

Le jalon pédagogique ajoute E dans le laboratoire. Les configurations A à D et leurs mesures précédentes restent disponibles.

```powershell
.venv\Scripts\python.exe -m experiments.prompt_engineering diagnose-ollama
.venv\Scripts\python.exe -m experiments.prompt_engineering two-pass-smoke --output experiments/prompt_engineering/results/mon_essai_E --allow-network
```

Cette petite comparaison utilise A, D et E sur S02 et S18, avec une répétition par fournisseur. E utilise deux appels au modèle, avec au plus un appel de correction partagé entre les deux étapes. Le temps total d’une cellule E est limité à 85 secondes. Chaque passe conserve sa sortie brute, les faits sélectionnés, son usage et ses éventuels rejets.

Les configurations et scénarios peuvent être choisis explicitement.

```powershell
.venv\Scripts\python.exe -m experiments.prompt_engineering two-pass-targeted --output experiments/prompt_engineering/results/essai_cible_E --providers openrouter --configurations E --scenarios S02 S06 S12 S15 S19 S20 --allow-network
```

Un serveur Ollama déjà démarré sur le port standard peut être sélectionné uniquement dans le processus expérimental.

```powershell
.venv\Scripts\python.exe -m experiments.prompt_engineering two-pass-smoke --output experiments/prompt_engineering/results/essai_local_E --providers ollama --lab-ollama-url http://127.0.0.1:11434 --allow-network
```

Le diagnostic observé n’a trouvé aucun serveur sur les ports 11434 ou 11435 et aucun exécutable Ollama dans les emplacements usuels inspectés. Changer seulement l’URL ne suffit donc pas dans cet état. L’installation ou le démarrage d’Ollama et la disponibilité du modèle `qwen3:0.6b` restent à rétablir avant un essai local. La configuration de production n’a pas été modifiée.

La commande `campaign` conserve ses quatre configurations par défaut. Ajouter `--configurations A B C D E` prépare une campagne à cinq configurations lors de son lancement explicite. Elle comporte 600 cellules et entre 720 et 840 appels externes si toutes les cellules E atteignent leurs deux passes. Son coût doit être confirmé avant le lancement.

Le rapport de ce jalon est `RAPPORT_TWO_PASS_EXPERIMENT.md`. Les réponses rejetées restent dans les traces de comparaison et ne deviennent pas des réponses finales dans le paquet de notation à l’aveugle.
