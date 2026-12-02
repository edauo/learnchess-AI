import math
import os

import httpx

DEFAULT_MODEL = "nomic-embed-text-v2-moe"


def embed(texts, *, model, query=False, timeout=30):
    prefix = "search_query: " if query else "search_document: "
    url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/") + "/api/embed"
    with httpx.Client(timeout=timeout, trust_env=False) as client:
        response = client.post(url, json={"model": model, "input": [prefix + text for text in texts],
                                         "truncate": False})
        response.raise_for_status()
        data = response.json()["embeddings"]
    if not isinstance(data, list) or len(data) != len(texts):
        raise ValueError("Nombre de vecteurs incorrect")
    normalized = []
    dimensions = len(data[0])
    for vector in data:
        if len(vector) != dimensions or not all(math.isfinite(value) for value in vector):
            raise ValueError("Vecteur invalide")
        length = math.hypot(*vector)
        if not length:
            raise ValueError("Vecteur vide")
        normalized.append([value / length for value in vector])
    return normalized
