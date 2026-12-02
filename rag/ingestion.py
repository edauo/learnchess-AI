import argparse
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import chess

from .chunking import concept_chunk
from .embeddings import DEFAULT_MODEL, embed

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE = ROOT / "knowledge"
INDEX = ROOT / "rag" / "vector_store" / "index.json"
DENSE_INDEX = INDEX.with_name("dense.json")
VERSION = 1


def chunks(root=KNOWLEDGE):
    sources = json.loads((root / "metadata/sources.json").read_text(encoding="utf-8"))
    result = [concept_chunk(path, path.read_text(encoding="utf-8"), sources)
              for path in sorted(root.glob("[0-9][0-9]_*/*.md"))]
    for path in sorted(root.glob("08_*/*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            board = chess.Board(row["fen"])
            if not board.is_valid():
                raise ValueError(f"Position invalide : {row['id']}")
            if row.get("setup"):
                move = board.parse_uci(row["setup"])
                if not move:
                    raise ValueError(f"Coup de préparation nul : {row['id']}")
                board.push(move)
            solution = row["line"]
            if not solution or solution[0] != row["best_move"]:
                raise ValueError(f"Solution incohérente : {row['id']}")
            initial = board.fen()
            san = []
            for uci in solution:
                move = board.parse_uci(uci)
                if not move or board.is_game_over():
                    raise ValueError(f"Coup impossible : {row['id']}")
                san.append(board.san(move))
                board.push(move)
            if row.get("mate") and not board.is_checkmate():
                raise ValueError(f"Mat annoncé absent : {row['id']}")
            result.append({
                "id": row["id"], "title": row["title"], "category": "08_annotated_positions",
                "level": row["difficulty"], "keywords": row["theme"], "fen": initial,
                "text": "Exemple indépendant. " + row["explanation"] + " Ligne SAN : " + " ".join(san),
                "references": [sources[row["source"]], *([row["reference"]] if "reference" in row else [])],
            })
    if len({chunk["id"] for chunk in result}) != len(result):
        raise ValueError("Identifiant de document en double")
    return result


def build_index(*, root=KNOWLEDGE, output=INDEX, model=None):
    records = chunks(root)
    vectors = []
    if model:
        cached = {}
        if output.is_file():
            previous = json.loads(output.read_text(encoding="utf-8"))
            if previous["version"] == VERSION and previous["model"] == model:
                cached = {json.dumps(row, sort_keys=True): vector
                          for row, vector in zip(previous["chunks"], previous["vectors"])}
        for start in range(0, len(records), 8):
            batch = records[start:start + 8]
            keys = [json.dumps(row, sort_keys=True) for row in batch]
            missing = [f"{row['title']}\n{row['keywords']}\n{row['text']}"
                       for row, key in zip(batch, keys) if key not in cached]
            generated = iter(embed(missing, model=model) if missing else ())
            vectors.extend(cached[key] if key in cached else next(generated) for key in keys)
        if len({len(vector) for vector in vectors}) != 1:
            raise ValueError("Dimensions incohérentes entre les lots")
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        temporary.write_text(json.dumps({
            "version": VERSION, "model": model, "chunks": records, "vectors": vectors,
        }, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
    return len(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Indexer la base échiquéenne locale")
    parser.add_argument("--dense", action="store_true", help="Calculer aussi les vecteurs via Ollama")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()
    from backend.main import load_config
    load_config()
    print(f"{build_index(output=DENSE_INDEX if args.dense else INDEX, model=args.model if args.dense else None)} passages indexés")
