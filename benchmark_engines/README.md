# Benchmark moteurs → LLM

Laboratoire isolé du coach LearnChess AI. Aucun fichier de l’application n’est importé ou modifié.

## État initial de cet environnement

- **Stockfish** : disponible à `../LearnChessAI/engines/stockfish.exe` (binaire constaté dans le projet; le benchmark enregistre son identité UCI et ses sorties).
- **Ollama** : client `0.40.18` trouvé, mais le serveur local `127.0.0.1:11434` ne répond pas au moment de l’audit. La disponibilité de `qwen2.5:3b` ne peut donc pas être confirmée par `ollama list`.
- **Lc0 / Maia** : aucun exécutable ou réseau Maia détecté dans le projet. Aucun résultat n’est produit pour eux tant que les chemins ne sont pas configurés.
- **Matériel** : NVIDIA GeForce RTX 3050 Laptop GPU, 4 Go VRAM; CPU 16 processeurs logiques visibles. Le script configure les moteurs CPU par défaut.
- **Dépendances** : Python 3.14.6 et `requests` sont présents. `python-chess` n’est pas présent dans l’interpréteur courant. Le script le requiert explicitement; installez les dépendances avec `python -m pip install -r requirements.txt`.

Les dix FEN et questions sont recopiés de `diagnostic_pipeline/02_TEST_POSITIONS.json`. La question est commune à tous les moteurs pour une position; système, génération et format de contexte sont identiques. Trois répétitions séquentielles sont enregistrées immédiatement en JSONL. La réponse brute reste intacte.

## Préparer et lancer

1. Vérifier `config.json`. Les chemins des moteurs peuvent être absolus ou relatifs à ce dossier. Pour Maia, renseigner un exécutable Lc0 et un réseau Maia compatible; le réseau n’est pas interchangeable avec un réseau général Lc0.
2. Installer les dépendances.
3. Démarrer Ollama séparément et confirmer `qwen2.5:3b` dans `ollama list`.
4. Lancer `python run_benchmark.py` depuis ce dossier. Une exécution reprend les expériences manquantes; `--force` recommence et écrase les sorties générées par le script.

Le budget moteur par défaut est profondeur 14, un thread, 32 MiB de hash; Lc0 et Maia utilisent des options CPU lorsque la version les accepte. Les évaluations de moteur ne sont pas comparables en force absolue : elles sont présentées à titre de contexte pour le LLM, sans déclarer le coup Maia optimal. Les sorties natives sont conservées pour audit.

## Livrables

- `outputs/engine_raw.jsonl` : sortie UCI brute et analyse normalisée par position/moteur.
- `outputs/llm_raw.jsonl` : réponses originales (une ligne par génération, moteur et répétition).
- `outputs/comparison.csv` : lignes prêtes à être notées; les notes humaines restent vides jusqu’à évaluation.
- `REPORT.md` : généré à la fin et distingue les observations, les limites et les jugements humains requis.

Pondérations prévues : exactitude échiquéenne 35 %, absence d'hallucinations 25 %, pédagogie 20 %, pertinence 10 %, naturel 10 %. L'exactitude des coups/légalité peut être contrôlée avec python-chess et un moteur de référence; pédagogie, naturel et pertinence nécessitent un annotateur humain. Une affirmation n'est appelée hallucination qu'après examen humain et vérification explicite; le script ne fabrique pas de décompte automatique.

## Installation des moteurs (quand l'accès réseau est disponible)

Le choix Maia recommandé pour ce laboratoire est **Maia-3 5M** : le dépôt officiel fournit un moteur UCI autonome et destine cette taille au CPU. Le script lui envoie `go nodes 1`, qui échantillonne la décision humaine prédite plutôt que de traiter Maia comme une recherche tactique. Les scores cp éventuels de Maia-3 sont des conversions de compatibilité issus de sa tête WDL; ils ne sont pas des évaluations Stockfish.

Dans ce dossier, créez un environnement Python isolé puis installez Maia-3 depuis son dépôt officiel :

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install git+https://github.com/CSSLab/maia3.git
.\.venv\Scripts\maia3-cache.exe --model maia3-5m
```

Configurez `maia_path` avec `.venv/Scripts/maia3-uci.exe` (ou `maia3-uci.exe` sur le PATH). `maia_args` est déjà réglé sur `--model maia3-5m --device cpu --no-use-amp`.

Pour Lc0, utilisez l’archive CPU officielle Windows, par exemple Lc0 0.32.1 CPU DNNL ou OpenBLAS depuis [les releases Lc0](https://github.com/LeelaChessZero/lc0/releases). Vérifiez le SHA-256 publié avec la release avant extraction. Téléchargez ensuite un réseau général depuis la page officielle [Best Networks de Lc0](https://lczero.org/play/networks/bestnets/), configurez `lc0_path` et `lc0_network_path`, puis relancez. Le programme conserve les sorties propres à chaque moteur; il ne remplace aucun moteur du coach.

Pour exécuter le benchmark complet, le terminal qui lance `run_benchmark.py` doit pouvoir joindre Ollama sur `127.0.0.1:11434` et voir `qwen2.5:3b` dans l’API `/api/tags`. Après avoir installé/configuré un moteur ou restauré l’accès au modèle, utilisez `python run_benchmark.py --force` afin que les tentatives précédemment ignorées soient recalculées.

## Pilot Stockfish / Lc0 / Maia

This focused pilot uses three positions (pin, tactical danger, candidate-move comparison), three generations per engine, and a 2-second UCI budget for Stockfish/Lc0. Maia-3 keeps its human-move prediction mode (`go nodes 1`). The pilot expects 27 LLM answers and stores them separately in `outputs_pilot_20261128/`. Available engine analyses are reused on reruns.

From this folder, rerun the following command when Ollama and `qwen2.5:3b` are reachable from the same terminal:

```powershell
.\.venv\Scripts\python.exe .\run_benchmark.py `
  --position-ids P03_PIN P05_DEFENSE P10_CANDIDATE_COMPARISON `
  --output-dir outputs_pilot_20261128 `
  --engine-movetime-ms 2000 `
  --conditions stockfish lc0 maia
```

The nine engine analyses are already computed. The current environment could not connect to Ollama, so it recorded 27 `skipped_llm_unavailable` statuses. Rerun the same command after Ollama is reachable. `llm_raw.jsonl` retains the attempt history; the report and `comparison.csv` show only the latest status per repetition.
