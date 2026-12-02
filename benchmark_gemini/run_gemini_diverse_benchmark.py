"""Run a small, multi-topic Gemini chess-coaching pilot with resumable JSONL output."""

from __future__ import annotations

import json
import os
import socket
import sys
import time
import csv
from datetime import datetime, timezone
from pathlib import Path

import run_gemini_benchmark as api


ROOT = Path(__file__).resolve().parent
CASES_FILE = ROOT / "05_GEMINI_TEST_CASES.json"
OUT = ROOT / "06_GEMINI_GENERALIZATION.jsonl"
EVALUATION = ROOT / "07_GEMINI_GENERALIZATION_EVALUATION.csv"
REPETITIONS = 2
SYSTEM_PROMPT = (
    "Tu es un coach d'échecs conversationnel. Réponds naturellement en français à la question. "
    "Appuie-toi sur les faits et la position fournis. N'invente pas de pièce, de menace ou de variante. "
    "Si les données ne permettent pas de déterminer le meilleur coup, dis-le clairement."
)


def load_cases() -> list[dict]:
    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    ids = [case.get("case_id") for case in cases]
    if not cases or len(ids) != len(set(ids)) or any(not case.get(k) for case in cases for k in ("fen", "question", "context")):
        raise ValueError("Test cases must have unique IDs and non-empty FEN, question, and context fields")
    return cases


def completed_pairs() -> set[tuple[str, int]]:
    done = set()
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("status") == "completed":
                done.add((row.get("case_id"), row.get("repetition")))
    return done


def append_result(row: dict) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def write_evaluation_template(cases: list[dict]) -> None:
    fields = ["case_id", "category", "repetition", "status", "answer",
              "factual_accuracy_0_to_5", "hallucination_control_0_to_5",
              "relevance_0_to_5", "pedagogy_0_to_5", "naturalness_0_to_5", "notes"]
    previous = {}
    if EVALUATION.exists():
        with EVALUATION.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                previous[(row.get("case_id"), row.get("repetition"))] = row
    latest = {}
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            latest[(row.get("case_id"), row.get("repetition"))] = row
    with EVALUATION.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for case in cases:
            for repetition in range(1, REPETITIONS + 1):
                key = (case["case_id"], repetition)
                current = latest.get(key, {})
                old = previous.get(key, {})
                writer.writerow({
                    "case_id": case["case_id"], "category": case["category"],
                    "repetition": repetition, "status": current.get("status", "pending"),
                    "answer": current.get("raw_response", ""),
                    **{field: old.get(field, "") for field in fields[5:]},
                })


def main() -> int:
    api_key = api.load_api_key()
    if not api_key:
        print("GEMINI_API_KEY not found in environment or test/.env.", file=sys.stderr)
        return 2
    try:
        socket.getaddrinfo("generativelanguage.googleapis.com", 443)
    except OSError as exc:
        print(f"Gemini API host is unreachable from this environment: {exc}", file=sys.stderr)
        return 3

    cases = load_cases()
    done = completed_pairs()
    total = len(cases) * REPETITIONS
    for case in cases:
        for repetition in range(1, REPETITIONS + 1):
            if (case["case_id"], repetition) in done:
                print(f"SKIP {case['case_id']}/{repetition}: already completed")
                continue
            user_prompt = (
                f"Question : {case['question']}\n\nPosition (FEN) : {case['fen']}\n\n"
                f"Contexte factuel :\n{case['context']}\n\n"
                "Explique clairement la position et réponds directement."
            )
            request_case = {
                "system_prompt": SYSTEM_PROMPT,
                "user_prompt": user_prompt,
            }
            row = {
                "case_id": case["case_id"],
                "category": case["category"],
                "repetition": repetition,
                "model": api.MODEL,
                "provider": "Google Gemini API",
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "fen": case["fen"],
                "question": case["question"],
                "context": case["context"],
                "system_prompt": SYSTEM_PROMPT,
                "user_prompt": user_prompt,
                "generation_config": {"temperature": 0.3, "max_output_tokens": 2048},
                "timeout_seconds": api.TIMEOUT_SECONDS,
            }
            started = time.monotonic()
            try:
                row["raw_response"], row["usage_metadata"] = api.request_gemini(api_key, request_case)
                row["status"] = "completed"
            except Exception as exc:
                row["status"] = "generation_error"
                detail = exc.read().decode("utf-8", errors="replace") if hasattr(exc, "read") else str(exc)
                row["error"] = f"{type(exc).__name__}: {detail}"
            row["duration_seconds"] = round(time.monotonic() - started, 3)
            append_result(row)
            print(f"{row['status'].upper()} {case['case_id']}/{repetition} ({row['duration_seconds']}s) - saved")

            error = row.get("error", "").lower()
            if any(marker in error for marker in ("401", "403", "429", "api key not valid", "resource_exhausted")):
                print("Stopping after an authentication, access, or quota error. The failed call was saved.", file=sys.stderr)
                return 1

    write_evaluation_template(cases)
    print(f"Finished {total} expected generations. Results: {OUT}")
    print(f"Evaluation template: {EVALUATION}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
