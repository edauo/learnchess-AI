"""Read-only diagnostics and a process-local override for the lab."""
from contextlib import contextmanager
import os
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from unittest.mock import patch


def public_endpoint(url):
    parsed = urlsplit(url)
    try:
        return f"{parsed.scheme}://{parsed.hostname}:{parsed.port or (443 if parsed.scheme == 'https' else 80)}"
    except ValueError:
        return "invalid_endpoint"


async def diagnose():
    configured = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").strip().rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b").strip()
    urls = list(dict.fromkeys((configured, "http://127.0.0.1:11434", "http://127.0.0.1:11435")))
    checks = []
    async with httpx.AsyncClient(timeout=2, trust_env=False) as client:
        for url in urls:
            row = {"endpoint": public_endpoint(url), "configured": url == configured, "model_requested": model}
            try:
                response = await client.get(url+"/api/tags")
                row["status"] = response.status_code
                response.raise_for_status()
                names = [item["name"] for item in response.json()["models"]]
                row["model_installed"] = model in names
                row["models_available"] = names
                if model in names:
                    shown = await client.post(url+"/api/show", json={"model": model})
                    shown.raise_for_status()
                    row["capabilities"] = shown.json().get("capabilities", [])
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
                row["error"] = type(error).__name__
            checks.append(row)
    candidates = [Path("C:/Users/mouad/AppData/Local/Programs/Ollama/ollama.exe"),
                  Path("C:/Program Files/Ollama/ollama.exe")]
    return {"checks": checks, "binary_in_usual_locations": any(path.is_file() for path in candidates),
            "proxy_environment_used": False,
            "configured_timeout_seconds": os.getenv("OLLAMA_TIMEOUT_SECONDS", "25"),
            "production_configuration_changed": False}


@contextmanager
def lab_endpoint(url):
    if url is None:
        yield
        return
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or parsed.hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("lab_override_requires_loopback_url")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("invalid_lab_override")
    with patch.dict(os.environ, {"OLLAMA_URL": url.rstrip("/")}):
        yield
