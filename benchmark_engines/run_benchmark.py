from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import requests

try:
    import chess
except ImportError:
    chess = None


ROOT = Path(__file__).resolve().parent
SYSTEM = (
    "Tu es un coach d'échecs pédagogique. Réponds en français à la question en tenant compte "
    "uniquement de la position et des données moteur fournies. Distingue les faits vérifiables "
    "des interprétations. Si les données ne suffisent pas, indique-le. Ne prétends pas qu'un "
    "coup est objectivement optimal sans analyse tactique qui le confirme. Réponse claire et naturelle."
)
PROMPT_VERSION = "same-system-v1"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_path(value: str) -> Path | None:
    if not value:
        return None
    path = Path(value)
    return path if path.is_absolute() else (ROOT / path).resolve()


def resolve_executable(value: str) -> Path | str | None:
    path = resolve_path(value)
    if path and path.is_file():
        return path
    return shutil.which(value) if value else None


def uci_engine(executable: Path, fen: str, depth: int, threads: int, hash_mb: int,
               extra_args: list[str] | None = None, network: Path | None = None,
               go_command: str | None = None) -> dict:
    args = [str(executable)] + (extra_args or [])
    if network:
        # Lc0 parses weights as a single long-option token; a separate path is rejected.
        args += [f"--weights={network}"]
    start = time.time()
    proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                            bufsize=1)
    lines: list[str] = []

    def send(line: str):
        proc.stdin.write(line + "\n")
        proc.stdin.flush()

    def until(pattern: str, timeout: float = 60) -> list[str]:
        found = []
        deadline = time.time() + timeout
        while time.time() < deadline:
            line = proc.stdout.readline()
            if line:
                line = line.rstrip("\r\n")
                found.append(line)
                if re.search(pattern, line):
                    return found
            elif proc.poll() is not None:
                break
        raise TimeoutError(f"UCI timeout attendu={pattern}; sortie={found[-20:]}")

    try:
        send("uci")
        lines += until(r"uciok")
        send(f"setoption name Threads value {threads}")
        send(f"setoption name Hash value {hash_mb}")
        send("isready")
        lines += until(r"readyok")
        send(f"position fen {fen}")
        command = go_command or f"go depth {depth}"
        send(command)
        lines += until(r"^bestmove\s")
        send("quit")
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
    finally:
        if proc.poll() is None:
            proc.kill()
    raw = "\n".join(lines)
    board = chess.Board(fen) if chess else None
    best_uci = None
    pv_uci: list[str] = []
    score_cp = None
    score_mate = None
    final_info = next((line for line in reversed(lines) if line.startswith("info ") and " pv " in line), "")
    best_line = next((line for line in reversed(lines) if line.startswith("bestmove ")), "")
    if best_line:
        best_uci = best_line.split()[1]
    if final_info:
        match = re.search(r"\bscore cp (-?\d+)", final_info)
        mate = re.search(r"\bscore mate (-?\d+)", final_info)
        score_cp = int(match.group(1)) if match else None
        score_mate = int(mate.group(1)) if mate else None
        if " pv " in final_info:
            pv_uci = final_info.split(" pv ", 1)[1].split()
    san = [] if chess else None
    all_legal = None
    bestmove_san = None
    bestmove_legal = None
    if board:
        if best_uci and best_uci != "(none)":
            try:
                best_move = chess.Move.from_uci(best_uci)
                bestmove_legal = best_move in board.legal_moves
                if bestmove_legal:
                    bestmove_san = board.san(best_move)
            except ValueError:
                bestmove_legal = False
        all_legal = True
        probe = board.copy()
        for move_text in pv_uci:
            try:
                move = chess.Move.from_uci(move_text)
                if move not in probe.legal_moves:
                    all_legal = False
                    break
                san.append(probe.san(move))
                probe.push(move)
            except ValueError:
                all_legal = False
                break
    return {
        "available": True, "executable": str(executable), "network": str(network) if network else None,
        "search_command": command, "depth_requested": depth if not go_command else None,
        "bestmove_uci": best_uci, "pv_uci": pv_uci,
        "bestmove_san": bestmove_san, "bestmove_legal": bestmove_legal,
        "pv_san": san, "pv_consistent_with_bestmove": bool(best_uci and pv_uci and pv_uci[0] == best_uci),
        "score_cp_engine_perspective": score_cp,
        "score_mate_engine_perspective": score_mate, "pv_moves_legal": all_legal,
        "elapsed_seconds": round(time.time() - start, 3), "native_uci": raw,
    }


def analyze(name: str, executable: Path | str | None, network: Path | None, fen: str, conf: dict) -> dict:
    if not executable or not executable.is_file():
        return {"available": False, "reason": "executable_missing_or_unconfigured"}
    if network and not network.is_file():
        return {"available": False, "reason": "network_file_missing", "network": str(network)}
    if name == "maia":
        args = ec_args = conf.get("maia_args", [])
        return uci_engine(executable, fen, conf["depth"], conf["threads"], conf["hash_mb"],
                          args, None, "go nodes 1")
    # Let the official Windows CPU build select its compiled CPU backend.
    args = []
    try:
        go_command = f"go movetime {conf['movetime_ms']}" if conf.get("movetime_ms") else None
        return uci_engine(executable, fen, conf["depth"], conf["threads"], conf["hash_mb"],
                          args, network, go_command)
    except Exception as exc:
        return {"available": False, "reason": f"engine_error:{type(exc).__name__}:{exc}"}


def call_ollama(conf: dict, question: str, fen: str, context: dict, repetition: int) -> dict:
    url = conf["base_url"].rstrip("/") + "/api/chat"
    user = (
        f"FEN: {fen}\nQuestion: {question}\nDonnées moteur (JSON): "
        f"{json.dumps(context, ensure_ascii=False, separators=(',', ':'))}\n"
        "Explique la position et réponds directement à la question."
    )
    payload = {"model": conf["model"], "messages": [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": user}], "stream": False,
                "options": {"temperature": conf["temperature"], "seed": conf["seed"] + repetition}}
    started = time.time()
    response = requests.post(url, json=payload, timeout=conf["timeout_seconds"])
    response.raise_for_status()
    data = response.json()
    return {"status": "complete", "raw_response": data, "text": data.get("message", {}).get("content", ""),
            "prompt": payload["messages"], "options": payload["options"],
            "elapsed_seconds": round(time.time() - started, 3)}


def append_jsonl(path: Path, obj: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")
        f.flush()


def read_ids(path: Path, key: str, accept=lambda row: True) -> set[str]:
    if not path.exists():
        return set()
    result = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        x = json.loads(line)
        if accept(x):
            result.add(key(x))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Efface les sorties précédentes puis recommence")
    parser.add_argument("--position-ids", nargs="+", help="Subset of position IDs")
    parser.add_argument("--output-dir", help="Isolated output directory, relative to this lab or absolute")
    parser.add_argument("--engine-movetime-ms", type=int,
                        help="UCI time budget for Stockfish/Lc0; Maia remains on go nodes 1")
    parser.add_argument("--conditions", nargs="+", choices=("stockfish", "lc0", "maia", "stockfish_plus_maia"),
                        default=("stockfish", "lc0", "maia", "stockfish_plus_maia"),
                        help="Engine evidence conditions sent to the LLM")
    args = parser.parse_args()
    config = load_json(ROOT / "config.json")
    positions = load_json(ROOT / config["positions_file"])
    if args.position_ids:
        requested = set(args.position_ids)
        positions = [p for p in positions if p["id"] in requested]
        missing = requested - {p["id"] for p in positions}
        if missing:
            parser.error("Unknown position IDs: " + ", ".join(sorted(missing)))
    if not positions:
        parser.error("No positions selected")
    if args.engine_movetime_ms is not None and args.engine_movetime_ms <= 0:
        parser.error("--engine-movetime-ms must be positive")
    out_value = args.output_dir or config["output_dir"]
    out_path = Path(out_value)
    out = out_path if out_path.is_absolute() else ROOT / out_path
    report_path = out / "REPORT.md" if args.output_dir else ROOT / "REPORT.md"
    engine_file, llm_file = out / "engine_raw.jsonl", out / "llm_raw.jsonl"
    if args.force:
        for p in (engine_file, llm_file):
            if p.exists():
                p.unlink()
    ec, lc = dict(config["engine"]), config["llm"]
    if args.engine_movetime_ms is not None:
        ec["movetime_ms"] = args.engine_movetime_ms
    binaries = {n: resolve_executable(ec.get(n + "_path", "")) for n in ("stockfish", "lc0", "maia")}
    networks = {n: resolve_path(ec.get(n + "_network_path", "")) for n in ("lc0", "maia")}
    out.mkdir(parents=True, exist_ok=True)
    metadata = {"position_ids": [p["id"] for p in positions], "conditions": list(args.conditions),
                "repetitions": config["repetitions"], "llm": lc, "engine": ec,
                "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    (out / "run_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    engine_done = read_ids(engine_file, lambda x: f"{x['position_id']}|{x['engine']}",
                           lambda x: x.get("analysis", {}).get("available", False))
    engine_records = [json.loads(line) for line in engine_file.read_text(encoding="utf-8").splitlines()
                      if line.strip()] if engine_file.exists() else []
    cache: dict[tuple[str, str], dict] = {}
    for position in positions:
        for name in ("stockfish", "lc0", "maia"):
            key = f"{position['id']}|{name}"
            if key in engine_done:
                raw = next((x for x in reversed(engine_records)
                            if x.get("position_id") == position["id"] and x.get("engine") == name
                            and x.get("analysis", {}).get("available", False)), None)
                if raw:
                    cache[(position["id"], name)] = raw["analysis"]
                continue
            result = analyze(name, binaries.get(name), networks.get(name), position["fen"], ec)
            record = {"position_id": position["id"], "fen": position["fen"], "engine": name,
                      "analysis": result, "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            append_jsonl(engine_file, record)
            cache[(position["id"], name)] = result
    llm_done = read_ids(llm_file, lambda x: f"{x['position_id']}|{x['condition']}|{x['repetition']}",
                        lambda x: x.get("status") == "complete")
    try:
        tags = requests.get(lc["base_url"].rstrip("/") + "/api/tags", timeout=5).json().get("models", [])
        model_available = any(m.get("name") == lc["model"] for m in tags)
    except Exception as exc:
        tags, model_available = [], False
        llm_error = f"{type(exc).__name__}: {exc}"
    else:
        llm_error = "serveur joignable, modèle absent"
    conditions = list(args.conditions)
    for position in positions:
        for condition in conditions:
            components = ("stockfish", "maia") if condition == "stockfish_plus_maia" else (condition,)
            available = all(cache.get((position["id"], n), {}).get("available") for n in components)
            for repetition in range(1, config["repetitions"] + 1):
                key = f"{position['id']}|{condition}|{repetition}"
                if key in llm_done:
                    continue
                if not available:
                    record = {"position_id": position["id"], "condition": condition, "repetition": repetition,
                              "status": "skipped_engine_unavailable", "components": components}
                elif not model_available:
                    record = {"position_id": position["id"], "condition": condition, "repetition": repetition,
                              "status": "skipped_llm_unavailable", "reason": llm_error,
                              "model": lc["model"], "tags_response": tags}
                else:
                    ctx = {n: {k: v for k, v in cache[(position["id"], n)].items()
                               if k not in ("native_uci", "executable")} for n in components}
                    for evidence in ctx.values():
                        pv = evidence.get("pv_uci", [])
                        if pv and evidence.get("bestmove_uci") and pv[0] != evidence["bestmove_uci"]:
                            # Some policy engines emit a sampled bestmove beside a stale/non-matching PV.
                            # Keep the selected move and score, but never send contradictory move lines to the LLM.
                            evidence["pv_uci"] = []
                            evidence["pv_san"] = []
                            evidence["pv_consistent_with_bestmove"] = False
                    try:
                        record = call_ollama(lc, position["question"], position["fen"], ctx, repetition)
                    except Exception as exc:
                        record = {"status": "generation_error", "reason": f"{type(exc).__name__}: {exc}"}
                    record.update({"position_id": position["id"], "condition": condition,
                                   "repetition": repetition, "model": lc["model"],
                                   "system_prompt_version": PROMPT_VERSION})
                append_jsonl(llm_file, record)
    write_outputs(positions, config, cache, llm_file, out, conditions, report_path)
    print(f"Benchmark prêt. Sorties: {out}")


def write_outputs(positions, config, cache, llm_file, out, conditions, report_path):
    llm_history = [json.loads(line) for line in llm_file.read_text(encoding="utf-8").splitlines()] if llm_file.exists() else []
    # Keep append-only history in JSONL, but display only the latest result per generation.
    latest = {}
    for row in llm_history:
        key = (row.get("position_id"), row.get("condition"), row.get("repetition"))
        latest[key] = row
    llm = list(latest.values())
    engine_file = out / "engine_raw.jsonl"
    engine_rows = [json.loads(line) for line in engine_file.read_text(encoding="utf-8").splitlines()] if engine_file.exists() else []
    csv_path = out / "comparison.csv"
    fields = ["position_id", "condition", "repetition", "status", "llm_model", "answer",
              "chess_accuracy_35", "hallucination_control_25", "pedagogy_20", "relevance_10", "naturalness_10",
              "weighted_score_100", "human_notes"]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in llm:
            writer.writerow({"position_id": row.get("position_id"), "condition": row.get("condition"),
                             "repetition": row.get("repetition"), "status": row.get("status"),
                             "llm_model": row.get("model"), "answer": row.get("text", ""),
                             "chess_accuracy_35": "", "hallucination_control_25": "", "pedagogy_20": "",
                             "relevance_10": "", "naturalness_10": "", "weighted_score_100": "",
                             "human_notes": ""})
    statuses = {}
    for row in llm:
        statuses[row.get("condition", "unknown")] = statuses.get(row.get("condition", "unknown"), 0) + (row.get("status") == "complete")
    engine_status = {}
    for row in engine_rows:
        engine_status.setdefault(row["engine"], []).append(row["analysis"])
    lines = ["# Rapport — benchmark moteurs et LLM", "", "## Résultats observés", "",
             f"Positions: {len(positions)}. Analyses Stockfish terminées: {sum(x.get('available', False) for x in engine_status.get('stockfish', []))}/{len(positions)}.",
             f"Générations LLM terminées: {sum(1 for x in llm if x.get('status') == 'complete')} / {len(llm)} tentatives.", "",
             "| Moteur | Analyses disponibles | Version/configuration |", "|---|---:|---|"]
    for name in ("stockfish", "lc0", "maia"):
        rows = engine_status.get(name, [])
        success = sum(x.get("available", False) for x in rows)
        native = next((x.get("native_uci", "") for x in rows if x.get("native_uci")), "")
        version = re.search(r"(?m)^id name (.+)$", native)
        detail = version.group(1) if version else (rows[0].get("reason", "non configuré") if rows else "non exécuté")
        lines.append(f"| {name} | {success}/{len(positions)} | {detail} |")
    pv_mismatches = {name: sum(bool(x.get("pv_uci")) and bool(x.get("bestmove_uci"))
                                and x["pv_uci"][0] != x["bestmove_uci"]
                                for x in engine_status.get(name, []))
                     for name in ("stockfish", "lc0", "maia")}
    mismatch_text = ", ".join(f"{name}: {count}" for name, count in pv_mismatches.items() if count)
    if mismatch_text:
        lines += ["", f"UCI consistency note: PV first move differs from bestmove for {mismatch_text}. These PVs are omitted from LLM context; bestmove and native engine output are retained."]
    lines += ["", "| Condition LLM | Réponses terminées | Tentatives |", "|---|---:|---:|"]
    for cond in conditions:
        attempts = [x for x in llm if x.get("condition") == cond]
        count = sum(x.get("status") == "complete" for x in attempts)
        lines.append(f"| {cond} | {count} | {len(attempts)} |")
    lines += ["", "## Sorties observées par position", "",
              "| Position | Stockfish (UCI) | Évaluation (cp, perspective moteur) | Lc0 | Maia |",
              "|---|---|---:|---|---|"]
    for pos in positions:
        sf = cache.get((pos["id"], "stockfish"), {})
        lc0 = cache.get((pos["id"], "lc0"), {})
        maia = cache.get((pos["id"], "maia"), {})
        sf_move = sf.get("bestmove_uci", "indisponible")
        sf_cp = sf.get("score_cp_engine_perspective")
        lines.append(f"| {pos['id']} | {sf_move} | {sf_cp if sf_cp is not None else 'non parsé'} | "
                     f"{'disponible' if lc0.get('available') else 'indisponible'} | "
                     f"{'disponible' if maia.get('available') else 'indisponible'} |")
    llm_blocker = next((x.get("reason") for x in llm if x.get("status") == "skipped_llm_unavailable"), None)
    lines += ["", "## Limites et interprétation", "",
              f"Ollama / modèle `{config['llm']['model']}`: {'aucune génération terminée' + (f' ({llm_blocker})' if llm_blocker else '')}. Les métadonnées du modèle ne sont pas confirmées par le serveur.", "",
              ("Les réponses ne sont ni corrigées ni notées automatiquement. La légalité des variantes est contrôlée par python-chess si installé; les conclusions pédagogiques, la pertinence, le naturel et l'identification finale d'hallucinations demandent une revue humaine appuyée sur la position et la sortie UCI." if chess else "python-chess est indisponible dans cet environnement (réseau d'installation inaccessible); les variantes restent en UCI et les contrôles de légalité/SAN ne sont pas effectués. Installez requirements.txt pour les activer. La notation des réponses, la pédagogie, la pertinence, le naturel et la validation des hallucinations demandent une revue humaine."), "",
              "Un coup proposé par Maia est une tendance de décision humaine, pas une preuve d'optimalité. Pour la condition mixte, Stockfish apporte le repère tactique et Maia un indicateur de choix humain. Les scores moteur et recherches CPU ne sont pas assimilés à une vérité absolue.", "",
              "## Hypothèses à vérifier", "",
              "Les reponses generees contiennent des erreurs factuelles. Des exemples verifies figurent dans HALLUCINATIONS.md; la notation comparative complete reste a faire.", "",
              "Toute différence éventuelle de qualité entre conditions reste une hypothèse jusqu'à notation à l'aveugle des réponses complètes et examen des affirmations contre les positions et preuves moteur.", "",
              "## Évaluation humaine", "",
              "Attribuer une note de 0 à 5 à chaque critère dans `comparison.csv`; le score pondéré sur 100 vaut 7×exactitude + 5×hallucinations + 4×pédagogie + 2×pertinence + 2×naturel (notes sur 5). Consigner chaque hallucination avec citation exacte, FEN, affirmation réfutée et preuve dans ce rapport après revue.", ""]
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
