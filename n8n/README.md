# Learn Chess AI · n8n

These workflows are optional orchestration exports for the existing FastAPI application. The board, legal-move validation and Stockfish remain authoritative in FastAPI. Empty `N8N_BASE_URL` keeps the established coach path.

## Import and activate

1. In n8n, import `workflow-a-facts.json` and `workflow-b-pedagogy.json` as separate workflows.
2. On each Webhook node, choose **Header Auth**. Use the same n8n credential in both with header name `X-LearnChess-Token`; its value must equal `N8N_WEBHOOK_TOKEN` in the private `.env` file.
3. Set `N8N_BASE_URL` in `.env` to the n8n origin. Set `N8N_FACTS_PATH` and `N8N_PEDAGOGY_PATH` to the production webhook paths shown in n8n.
4. Restart FastAPI after configuring `.env`. A normal move only updates the board and launches the existing asynchronous Stockfish analysis; conversational workflows run only for `/api/coach` requests.
5. Publish only after both workflows pass authenticated test-URL checks. Publishing activates the authenticated production webhook endpoints.

Workflow A currently validates identity and returns supplied Python facts as `facts_only`. Workflow B currently classifies a question and returns a `202 queued` handoff. These are importable orchestration scaffolds, not a complete deployable model pipeline: Python-chess/Stockfish execution, RAG retrieval, LLM nodes, output validator, and asynchronous callback/polling still need to be configured in the n8n instance. FastAPI falls back to the native coach whenever B queues work. No n8n response currently bypasses the server's final fact validation.

## Model routing

The existing application adapters are Ollama and OpenRouter. `GEMINI_API_KEY` currently serves the isolated benchmark and is not an application provider. The four intended modes are represented in the workflow switch: LOCAL uses Ollama/Qwen, GEMINI uses Gemini only when a credentialed HTTP node is configured, AUTO selects one provider using measured latency/quality configuration, and FINETUNED is gated pending a model endpoint. Do not enable AUTO until local measurements populate the environment values. No mode calls both providers.

## Dataset boundaries

- `knowledge/` and `rag/vector_store/` are the curated RAG corpus and index.
- `benchmark_engines/positions.json` is the ten-position benchmark fixture; existing Stockfish raw outputs already hold the reference analysis and must be reused.
- Fine-tuning preparation and results under `experiments/` and delivery directories remain untouched.
- Never ingest benchmark raw responses or holdout labels into `knowledge/`.

## Limitations

Exports are templates with no credentials and should be reviewed in the installed n8n version before activation. Streaming and asynchronous polling are not implemented in the web client. Existing RAG and provider modules remain the fallback until workflow outputs are independently validated. A benchmark report must be generated from real runs; no values are inferred from old partial results.
