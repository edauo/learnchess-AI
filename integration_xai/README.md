# Synergie XAI-Stockfish × prototype test/

Banc d'essai qui relie le module de Mohamed (vérification **en amont** : ce qu'on donne au LLM)
aux validateurs de `test/` (vérification **en aval** : ce que le LLM répond).

## Contenu

- `integration_xai/adapter.py` : convertit un contexte XAI (coups candidats, réponses uniques,
  branches rejouées, scores MultiPV) en preuves `PositionEvidence` de `test/`.
- `integration_xai/scenarios.py` : les scénarios A1-A3, T1, T3-T6 et SARFA, avec 25 affirmations
  de coach (15 vraies, 10 fausses). T2 est omis car il n'a pas de FEN.
- `integration_xai/run_synergy.py` : compare la décision des validateurs sans et avec les preuves XAI.
- `integration_xai/test_xai_synergy.py` : 4 tests unittest, ignorés si le dépôt XAI est absent.
- `validateurs.patch` : 2 correctifs proposés pour `backend/factual_validation.py` et `backend/fact_guard.py`.
- `resultats_sans_correctif.json`, `resultats_avec_correctif.json` : sorties brutes.

## Lancer (PowerShell, depuis test/)

```powershell
git clone https://github.com/MohamedAk123/LearnChessAI-XAI-Stockfish ..\LearnChessAI-XAI-Stockfish
.\.venv\Scripts\python.exe -m pip install numpy scipy python-dotenv
$env:XAI_STOCKFISH_DIR = (Resolve-Path ..\LearnChessAI-XAI-Stockfish).Path
$env:STOCKFISH_PATH = (Resolve-Path ..\LearnChessAI\engines\stockfish.exe).Path
.\.venv\Scripts\python.exe -m integration_xai.run_synergy .tmp\synergie
.\.venv\Scripts\python.exe -m unittest integration_xai.test_xai_synergy -v
# Correctifs, après relecture :
git apply integration_xai\validateurs.patch
```

Sans les correctifs, 6 sous-tests échouent volontairement : ils montrent les deux défauts des validateurs.
