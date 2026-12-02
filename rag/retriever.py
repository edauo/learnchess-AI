import asyncio
import json
import math
import os
import re
from collections import Counter
from functools import lru_cache
from time import perf_counter

import httpx

from backend.coach_diagnostics import event
from .chunking import tokens
from .embeddings import embed
from .ingestion import DENSE_INDEX, INDEX, VERSION
from backend.dialogue import topic
from backend.piece_analysis import activity_topics

STOP = set("a au aux ce ces cette comment dans de des du en est et il la le les mon on ou par pour que quel quelle quoi son un une what how the a is in my to of and can why with".split())
WEATHER = re.compile(r"\b(?:quel temps fait il|meteo|weather)\b")


def terms(text):
    return {word for word in tokens(text)
            if (len(word) > 2 or re.fullmatch(r"[a-h][1-8]", word)) and word not in STOP}


@lru_cache(maxsize=4)
def load_index(path, modified):
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["version"] != VERSION:
        raise ValueError("Version d’index inconnue")
    rows = data["chunks"]
    searchable = [terms(row["title"] + " " + row["keywords"] + " " + row["text"]) for row in rows]
    frequencies = Counter(word for words in searchable for word in words)
    return data, searchable, frequencies


def retrieve(query, *, index=None, limit=2, with_scores=False):
    if not os.getenv("RAG_ENABLED", "1").lower() in ("1", "true", "yes"):
        return []
    started = perf_counter()
    try:
        if index is None:
            dense_enabled = os.getenv("RAG_DENSE", "0").lower() in ("1", "true", "yes")
            index = DENSE_INDEX if (dense_enabled and DENSE_INDEX.is_file()
                                   and (not INDEX.is_file() or DENSE_INDEX.stat().st_mtime_ns >= INDEX.stat().st_mtime_ns)) else INDEX
        data, searchable, frequencies = load_index(index, index.stat().st_mtime_ns)
        normalized = " ".join(tokens(query))
        if WEATHER.search(normalized) and not re.search(r"\b(?:echecs|chess|pendule|clock)\b", normalized):
            return []
        concept = topic(normalized)
        related = activity_topics(normalized)
        search_text = f"{query} centre center central squares" if concept == "center_control" else query
        query_terms = terms(search_text)
        if not query_terms:
            return []
        vector = None
        if data["model"] and data["vectors"]:
            try:
                vector, = embed([search_text[:450]], model=data["model"], query=True, timeout=1.5)
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                event("rag.embeddings", outcome="lexical_fallback")
        ranked = []
        for i, row in enumerate(data["chunks"]):
            heading = terms(row["title"] + " " + row["keywords"])
            hits = query_terms & heading
            overlap = query_terms & searchable[i]
            lexical = sum((2 if word in hits else 0.5) * math.log1p(
                len(searchable) / frequencies[word]) for word in overlap)
            if row["id"] == concept:
                lexical += 5
            if row["id"] in related:
                lexical += 13 - 3 * related.index(row["id"])
            dense = 0.0
            if vector is not None and len(vector) == len(data["vectors"][i]):
                dense = sum(left * right for left, right in zip(vector, data["vectors"][i]))
            if lexical >= 2.1 or dense >= 0.77:
                ranked.append((lexical + 2 * max(0, dense), row))
        ranked.sort(key=lambda item: item[0], reverse=True)
        results = [row for score, row in ranked[:limit] if score >= 0.6 * ranked[0][0] or row["id"] in related]
        if limit >= 2 and related and results and results[0]["id"] == related[0]:
            complement = next((row for _, row in ranked if row["id"] == related[1]), None)
            if complement and complement not in results:
                results = [results[0], complement, *results[1:limit - 1]]
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        event("rag.retrieval", outcome="unavailable")
        return []
    event("rag.retrieval", outcome="hit" if results else "miss", count=len(results),
          document_ids=[row["id"] for row in results],
          duration_ms=round((perf_counter() - started) * 1000, 1))
    if with_scores:
        scores = {row["id"]: round(score, 3) for score, row in ranked}
        return [{**row, "relevance": scores[row["id"]]} for row in results]
    return results


async def references(question, *, hint=""):
    return await asyncio.to_thread(retrieve, f"{question} {hint}")


def prompt_context(passages):
    return [{"id": row["id"], "title": row["title"], "text": row["text"],
             "references": row["references"]} for row in passages]


def attribution(passages):
    return [{"title": row["title"], "references": row["references"]} for row in passages]
