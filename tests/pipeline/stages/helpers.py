"""Shared helper utilities for pipeline stage testing."""

import hashlib
from typing import Any, Dict, List, Tuple

import requests

from config.settings import settings


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """Calculate cosine similarity between two vectors.

    Args:
        a: First vector
        b: Second vector

    Returns:
        Cosine similarity score between 0 and 1

    Raises:
        ValueError: If vector dimensions don't match
    """
    if len(a) != len(b):
        raise ValueError(f"Vector dimension mismatch: {len(a)} vs {len(b)}")

    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(x * x for x in b) ** 0.5

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot / (norm_a * norm_b)


def embedding_hash(embedding: List[float]) -> str:
    """Generate a short hash of an embedding for comparison.

    Args:
        embedding: The embedding vector

    Returns:
        A 16-character hex hash
    """
    data = str(embedding).encode("utf-8")
    return hashlib.sha256(data).hexdigest()[:16]


def embedding_preview(embedding: List[float], n: int = 5) -> List[Any]:
    """Get a preview of an embedding vector.

    Args:
        embedding: The embedding vector
        n: Number of elements to show at start and end

    Returns:
        List with first n elements, "...", and last n elements
    """
    if len(embedding) <= n * 2:
        return embedding
    return embedding[:n] + ["..."] + embedding[-n:]


def get_embedding_with_metadata(text: str) -> Tuple[List[float], str]:
    """Get embedding from the news embedding service.

    Args:
        text: Text to embed

    Returns:
        Tuple of (embedding vector, model name used)

    Raises:
        requests.RequestException: If the API call fails
    """
    url = f"{settings.NEWS_EMBEDDING_BASE_URL}/embeddings"
    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {settings.NEWS_EMBEDDING_API_KEY}",
            "Content-Type": "application/json",
        },
        json={"input": text, "model": settings.NEWS_EMBEDDING_MODEL},
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    return data["data"][0]["embedding"], data.get("model", "unknown")


def fetch_point_from_qdrant(point_id: str) -> Dict[str, Any]:
    """Fetch a point (embedding + payload) from Qdrant by ID.

    Args:
        point_id: The Qdrant point ID

    Returns:
        Dictionary with 'vector' and 'payload' keys

    Raises:
        ValueError: If point not found
        requests.RequestException: If the API call fails
    """
    url = f"{settings.NEWS_QDRANT_URL}/collections/{settings.NEWS_QDRANT_COLLECTION}/points"

    headers = {
        "api-key": settings.NEWS_QDRANT_API_KEY,
        "Content-Type": "application/json",
    }

    payload = {
        "ids": [point_id],
        "with_payload": True,
        "with_vector": True,
    }

    response = requests.post(url, headers=headers, json=payload, timeout=30)
    response.raise_for_status()
    data = response.json()

    if not data.get("result"):
        raise ValueError(f"Point not found: {point_id}")

    return data["result"][0]


def get_relevance_interpretation(score: float) -> str:
    """Get human-readable interpretation of similarity score.

    Args:
        score: Cosine similarity score

    Returns:
        Description of the relevance level
    """
    if score >= 0.80:
        return "HIGH relevance - excellent match"
    elif score >= 0.65:
        return "MEDIUM relevance - above min threshold (0.65)"
    elif score >= 0.60:
        return "LOW relevance - at default threshold (0.60)"
    else:
        return "VERY LOW relevance - would be filtered out"
