"""Run the five-format chess-context experiment with Gemini, saving each call."""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE = PROJECT_ROOT / "diagnostic_context_formats" / "02_RAW_RESPONSES.jsonl"
OUT = Path(__file__).resolve().parent / "02_GEMINI_RESPONSES.jsonl"
MODEL = os.getenv("GEMINI_BENCHMARK_MODEL", "gemini-3.8-flash")
REPEATS = 3
TIMEOUT_SECONDS = 600


def load_cases() -> dict[str, dict[str, str]]:
    cases: dict[str, dict[str, str]] = {}
    with SOURCE.open(encoding="utf-8") as source:
        for line in source:
            item = json.loads(line)
            fmt = item.get("format_id")
            if fmt not in {"A", "B", "C", "D", "E"} or fmt in cases:
                continue
            messages = item["payload"]["messages"]
            cases[fmt] = {
                "system_prompt": messages[0]["content"],
                "user_prompt": messages[1]["content"],
                "question": item["question"],
                "context": item["context"],
            }
    if set(cases) != {"A", "B", "C", "D", "E"}:
        raise RuntimeError(f"Expected source formats A-E, found {sorted(cases)}")
    return cases


def completed_pairs() -> set[tuple[str, int]]:
    done: set[tuple[str, int]] = set()
    if OUT.exists():
        with OUT.open(encoding="utf-8") as current:
            for line in current:
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if item.get("status") == "completed":
                    done.add((item["format_id"], item["repetition"]))
    return done


def append_result(result: dict) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("a", encoding="utf-8") as target:
        target.write(json.dumps(result, ensure_ascii=False) + "\n")
        target.flush()
        os.fsync(target.fileno())


def load_api_key() -> str | None:
    # Prefer a process-level value, then read only the Gemini key from test/.env.
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if key:
        return key
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if not env_file.is_file():
        return None
    for line in env_file.read_text(encoding="utf-8-sig").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        name, value = stripped.split("=", 1)
        if name.strip() == "GEMINI_API_KEY":
            value = value.strip().strip("\"'")
            return value or None
    return None


def request_gemini(api_key: str, case: dict[str, str]) -> tuple[str, dict | None]:
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": case["system_prompt"]}]},
        "contents": [{"role": "user", "parts": [{"text": case["user_prompt"]}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 2048},
    }
    request = Request(
        endpoint,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        data = json.loads(response.read().decode("utf-8"))
    candidates = data.get("candidates") or []
    parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
    text = "".join(part.get("text", "") for part in parts if "text" in part)
    usage = data.get("usageMetadata")
    if not text:
        raise RuntimeError("Gemini returned no text candidate: " + json.dumps(data, ensure_ascii=False))
    return text, usage


def main() -> int:
    api_key = load_api_key()
    if not api_key:
        print("GEMINI_API_KEY not found. Add it to test/.env or set it in this PowerShell session.", file=sys.stderr)
        return 2

    cases = load_cases()
    done = completed_pairs()
    total = len(cases) * REPEATS

    for fmt in "ABCDE":
        case = cases[fmt]
        for repetition in range(1, REPEATS + 1):
            if (fmt, repetition) in done:
                print(f"SKIP {fmt}/{repetition}: already completed")
                continue

            started = time.monotonic()
            timestamp = datetime.now(timezone.utc).isoformat()
            result = {
                "format_id": fmt,
                "repetition": repetition,
                "model": MODEL,
                "provider": "Google Gemini API",
                "timestamp_utc": timestamp,
                "question": case["question"],
                "context": case["context"],
                "system_prompt": case["system_prompt"],
                "user_prompt": case["user_prompt"],
                "generation_config": {"temperature": 0.3, "max_output_tokens": 2048},
                "timeout_seconds": TIMEOUT_SECONDS,
            }
            try:
                result["raw_response"], result["usage_metadata"] = request_gemini(api_key, case)
                result["status"] = "completed"
            except (HTTPError, URLError, TimeoutError, RuntimeError, OSError, ValueError) as exc:
                result["status"] = "generation_error"
                detail = exc.read().decode("utf-8", errors="replace") if isinstance(exc, HTTPError) else str(exc)
                result["error"] = f"{type(exc).__name__}: {detail}"
            result["duration_seconds"] = round(time.monotonic() - started, 3)
            append_result(result)
            print(f"{result['status'].upper()} {fmt}/{repetition} ({result['duration_seconds']}s) — saved")

            error_text = result.get("error", "").lower()
            if any(code in error_text for code in ("401", "403", "429", "api key not valid", "resource_exhausted")):
                print("Stopping after authentication, access, or quota error. The failed call was saved.", file=sys.stderr)
                return 1

    print(f"Finished {total} runs. Results: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
