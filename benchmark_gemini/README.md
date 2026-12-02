# Gemini chess explanation benchmark

Isolated follow-up to `diagnostic_context_formats`: it reuses the same five context formats (A–E), question, system prompt, temperature, and output-token limit. Gemini calls run sequentially, three per format, with no Stockfish, RAG, or validator. Each response is appended and flushed to `02_GEMINI_RESPONSES.jsonl` immediately; completed runs are skipped on restart.

## Setup

From the test folder in PowerShell:

```powershell
.\benchmark_gemini\setup.ps1
```

This checks that Python is available. The runner uses Python's standard library, so no additional packages are needed. Gemini calls are made directly to the documented API. Nothing in LearnChessAI or the original Qwen experiment is modified.

## Configure and run

Add `GEMINI_API_KEY=your_key` to `test/.env` (that file is ignored by Git), or set it in the same PowerShell session. Then run:

```powershell
$env:GEMINI_API_KEY = "<your AI Studio API key>" # optional if the key is already in test/.env
python .\benchmark_gemini\run_gemini_benchmark.py
```

The default is `gemini-3.8-flash`; set `GEMINI_BENCHMARK_MODEL` to choose another Gemini API model. Check the Google AI Studio project's quota/billing before running. The key is read from the environment or `.env`, and is never written into the result file. Network access to `generativelanguage.googleapis.com` is required.

## Broader chess-coaching pilot

The initial A-E experiment varies context format for one opening question. To check whether the result generalizes to other chess tasks, use the isolated five-case pilot (opening, pin, immediate threat, candidate comparison, and correction of a false assertion). It makes two repetitions per case and saves results after every API call.

From the `test` folder, run:

```powershell
python .\benchmark_gemini\run_gemini_diverse_benchmark.py
```

Expected output: 10 generations in `06_GEMINI_GENERALIZATION.jsonl` and a scoring sheet in `07_GEMINI_GENERALIZATION_EVALUATION.csv`. Completed calls are skipped on rerun; failed calls can be retried. The factual scoring guide is `08_GEMINI_GENERALIZATION_RUBRIC.md`.

The original missing E/1 run can be retried separately with:

```powershell
python .\benchmark_gemini\run_gemini_benchmark.py
```

That command skips completed runs and retries the outstanding E/1 request.

## Output and scoring

The output JSONL stores the exact prompts, raw response, model, timing, and token usage or provider error. After all runs, annotate each generation independently using the existing evaluation rubric in `diagnostic_context_formats/03_COMPARATIVE_RESULTS.csv`; do not count transport, access, or quota errors as comprehension failures.
