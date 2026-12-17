"""Optional n8n workflow adapter. The existing coach stays the offline fallback."""
import asyncio
import os
from time import perf_counter
from uuid import uuid4

import httpx

from .coach_diagnostics import event


class N8nUnavailable(RuntimeError):
    pass


def configured():
    return bool(os.getenv("N8N_BASE_URL", "").strip())


async def dispatch(workflow, payload, *, timeout=None):
    base = os.getenv("N8N_BASE_URL", "").strip().rstrip("/")
    if not base:
        raise N8nUnavailable("n8n is not configured")
    path = os.getenv(f"N8N_{workflow.upper()}_PATH", f"/webhook/learnchess/{workflow}").strip()
    secret = os.getenv("N8N_WEBHOOK_TOKEN", "").strip()
    try:
        budget = float(timeout or os.getenv("N8N_TIMEOUT_SECONDS", "8"))
        if not 0.1 <= budget <= 120 or not path.startswith("/"):
            raise ValueError
    except ValueError as error:
        raise N8nUnavailable("Invalid n8n timeout or path") from error
    headers = {"X-Request-ID": str(payload.get("request_id") or uuid4())}
    if secret:
        headers["X-LearnChess-Token"] = secret
    started = perf_counter()
    try:
        transport = httpx.AsyncHTTPTransport(retries=0)
        async with httpx.AsyncClient(timeout=budget, trust_env=False, transport=transport) as client:
            response = await client.post(base + path, json=payload, headers=headers)
            response.raise_for_status()
            result = response.json()
        if not isinstance(result, dict):
            raise ValueError("workflow response must be an object")
        event("n8n.workflow", workflow=workflow, outcome="success",
              duration_ms=round((perf_counter() - started) * 1000), status=response.status_code)
        return result
    except (httpx.HTTPError, ValueError) as error:
        event("n8n.workflow", workflow=workflow, outcome="fallback",
              duration_ms=round((perf_counter() - started) * 1000), error=type(error).__name__)
        raise N8nUnavailable("n8n workflow failed") from error


def dispatch_background(app, workflow, payload):
    """Spawn a best-effort delivery; key by request/position to collapse duplicates."""
    key = (payload.get("game_id"), payload.get("fen"), workflow)
    jobs = app.state.n8n_jobs
    existing = jobs.get(key)
    if existing and not existing.done():
        return
    async def run():
        try:
            await dispatch(workflow, payload)
        except N8nUnavailable:
            pass
        finally:
            jobs.pop(key, None)
    jobs[key] = asyncio.create_task(run())
