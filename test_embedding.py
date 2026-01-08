"""Test script to diagnose embedding service issues.

Fetches a vector embedding from Qdrant by ID, then tests cosine similarity
using the document's title as the query.

Usage:
    uv run python test_embedding.py <point_id>

Example:
    uv run python test_embedding.py 00000417b77061987f6e3f1f121a937d
"""
import sys
from typing import List, Tuple

import requests

from config.settings import settings


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """Calculate cosine similarity between two vectors."""
    if len(a) != len(b):
        raise ValueError(f"Vector dimension mismatch: {len(a)} vs {len(b)}")

    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(x * x for x in b) ** 0.5

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot / (norm_a * norm_b)


def get_interpretation(score: float) -> str:
    """Get human-readable interpretation of similarity score."""
    if score >= 0.80:
        return "HIGH relevance - excellent match"
    elif score >= 0.65:
        return "MEDIUM relevance - above min threshold (0.65)"
    else:
        return "LOW relevance - would be filtered out (below 0.65)"


def get_embedding_with_metadata(text: str) -> Tuple[List[float], str]:
    """Get embedding and return both vector and model name."""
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


def fetch_point_from_qdrant(point_id: str) -> dict:
    """Fetch a point (embedding + payload) from Qdrant by ID."""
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


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)

    point_id = sys.argv[1]

    # Show config being used
    print("=" * 60)
    print("Embedding Service Test")
    print("=" * 60)
    print(f"Qdrant URL:      {settings.NEWS_QDRANT_URL}")
    print(f"Collection:      {settings.NEWS_QDRANT_COLLECTION}")
    print(f"Embedding URL:   {settings.NEWS_EMBEDDING_BASE_URL}")
    print(f"Embedding Model: {settings.NEWS_EMBEDDING_MODEL}")
    print(f"Point ID:        {point_id}")
    print("=" * 60)

    
    # Fetch point from Qdrant
    print("\nFetching point from Qdrant...")
    try:
        point = fetch_point_from_qdrant(point_id)
    except requests.exceptions.RequestException as e:
        print(f"Error: Request failed: {e}")
        sys.exit(1)
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)

    target_embedding = point["vector"]
    metadata = point.get("payload", {}).get("metadata", {})
    title = metadata.get("title", "")
    source = metadata.get("source", "N/A")

    print(f"\nTarget embedding loaded: {len(target_embedding)} dimensions")
    print(f"Title:  {title}")
    print(f"Source: {source}")

    if not title:
        print("Error: No title found in metadata, cannot generate query")
        sys.exit(1)

    
    # Generate embedding using same format as NewsService
    query_text = f"Find a text passage that could answer below query:\n{title}"
    print("\n" + "=" * 60)
    print(f"\nGenerating embedding for:\n\"{query_text}\"")

    try:
        query_embedding, actual_model = get_embedding_with_metadata(query_text)
        print(f"\nQuery embedding generated: {len(query_embedding)} dimensions")
        print(f"Model used: {actual_model}")
    except requests.exceptions.RequestException as e:
        print(f"Error generating embedding: {e}")
        sys.exit(1)

    
    # Calculate cosine similarity
    try:
        similarity = cosine_similarity(query_embedding, target_embedding)
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)

    # Display results
    print("\n" + "=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"Cosine Similarity: {similarity:.4f}")
    print(f"Interpretation:    {get_interpretation(similarity)}")
    print("=" * 60)


if __name__ == "__main__":
    main()