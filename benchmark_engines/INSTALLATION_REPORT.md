# Rapport d’installation — benchmark Chess PFA

## Périmètre

Laboratoire indépendant : `test/benchmark_engines`. Les applications LearnChess AI et leurs moteurs/configurations de production n’ont pas été modifiés.

## État actuel

| Composant | État constaté |
|---|---|
| Python du laboratoire | `.venv` indépendant, Python 3.14.6. Python 3.12 n’a pas été installé; le venv utilise la version disponible. |
| Dépendances | `python-chess` 1.999 (`chess` 1.11.2), `requests` 2.34.2. Les imports et la compilation du lanceur ont été vérifiés. |
| Ollama / Qwen | Client Ollama 0.40.18 précédemment détecté. La session Codex ne peut pas joindre `127.0.0.1:11434`; la présence de `qwen2.5:3b` et une génération réelle doivent encore être vérifiées depuis le terminal local. |
| Stockfish | Réutilise `../../LearnChessAI/engines/stockfish.exe`; aucune installation/remplacement. Le précédent test a analysé les dix positions à profondeur 14. |
| Lc0 | `engines/lc0/lc0.exe`, version affichée `0.32.1` (CPU). Réseau sélectionné : `engines/lc0/network.pb.gz`, taille observée 149 758 071 octets. Smoke test UCI réussi depuis PowerShell : le réseau se charge avec le backend DNNL/BLAS CPU et Lc0 propose `d2d4`, légal dans la position initiale. |
| Maia-3 | Paquet `maia3` 0.1.0 et PyTorch 2.15.0 présents dans le venv du laboratoire. Checkpoint Maia-3 5M téléchargé depuis Hugging Face : `C:\Users\mouad\.cache\huggingface\hub\models--UofTCSSLab--Maia3-5M\snapshots\b6559de2398d7140b985f28fd2c19fb5e47ddabe\maia3-5m.pt`. L’utilisateur a confirmé le démarrage UCI (`Maia3 ready`) et un coup `e2e4` légal (`e4`). |

## Tests et résultats

- `python-chess`, `requests` importés dans le nouvel environnement virtuel.
- `run_benchmark.py` compile avec `py_compile` après correction de l’argument Lc0.
- Maia-3 : test UCI local rapporté réussi, sortie `e2e4` / `e4`, légalité confirmée.
- Stockfish : analyse antérieure des 10 positions enregistrée dans le laboratoire; refaire le benchmark après le test Lc0 pour rafraîchir toutes les sorties.
- Lc0 : smoke test UCI réussi; la première erreur venait de l’appel avec `--weights` et le chemin séparés. Le lanceur transmet maintenant `--weights=CHEMIN` comme argument unique.
- Ollama/Qwen : `ollama list` confirme `qwen2.5:3b` et `/api/tags` répond depuis le terminal PowerShell. Une génération Qwen réelle depuis Python reste à confirmer avec le benchmark.
- Aucune réponse ni mesure manquante n’a été fabriquée.

## Tentative de benchmark du 28/11/2026

- Test Python → `http://127.0.0.1:11434/api/tags` depuis l’environnement Codex : bloqué par Windows (`WinError 10013`, socket interdit par les autorisations de l’environnement). L’API répond bien lorsqu’elle est interrogée depuis le terminal local de l’utilisateur, mais cela ne garantit pas que le processus isolé Codex puisse la joindre.
- Les sorties moteur déjà présentes sont partielles : Stockfish 7/10 et Maia-3 6/10 ont des analyses disponibles; Lc0 n’a qu’1/6 dans ces anciennes entrées, les autres ayant expiré. La trace Lc0 indique `go depth 14` et une vitesse proche de 20 nœuds/s, puis un dépassement du délai UCI de 60 secondes. Cela n’invalide pas le smoke test Lc0 à 16 nœuds effectué dans le terminal local.
- Aucun des fichiers partiels ne contient de génération Qwen terminée. Ils ne constituent pas une comparaison complète et ne doivent pas servir à conclure quel moteur améliore le LLM.
- Le lancement intégral depuis l’environnement Codex n’a donc pas été effectué : la connexion à Ollama est bloquée et le budget profondeur actuel de Lc0 expire. Un lancement local demandera d’abord un budget de recherche Lc0 adapté au CPU ou une limite de nœuds, puis une vérification de génération Python vers Ollama.

## Avertissements observés

- Hugging Face a signalé que les requêtes étaient anonymes et que les liens symboliques ne sont pas pris en charge sur cette installation Windows. Le téléchargement du checkpoint Maia-3 s’est néanmoins achevé; ces avertissements n’ont pas bloqué l’utilisation constatée.
- Le modèle Lc0 choisi est un réseau moyen CPU/GPU; le débit dépend du processeur. Le test de fonctionnement doit être fait avant de lancer les 120 générations du benchmark.

## Étapes locales restantes

Depuis PowerShell, dans `test\benchmark_engines` :

1. Lancer une génération Qwen réelle depuis Python avec le benchmark.
2. Archiver les sorties préliminaires, puis relancer `./run_benchmark.ps1 -Force` pour ne pas réutiliser les anciens statuts d’indisponibilité.

Le processus Codex ne peut pas joindre Ollama sur localhost. Les vérifications et le smoke test Lc0 ont donc été réalisés par l’utilisateur dans son terminal Windows. La tentative de benchmark depuis le processus Codex a confirmé le blocage localhost et un timeout Lc0 au budget de profondeur configuré. Le test de génération Python → Qwen et le benchmark complet restent à exécuter dans un processus local autorisé avec une limite de calcul Lc0 adaptée.
