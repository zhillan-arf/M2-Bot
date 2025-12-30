"""Qdrant client initialization."""
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams
from config.settings import settings


def get_qdrant_client() -> QdrantClient:
    """Create and return a Qdrant client instance."""
    if settings.QDRANT_API_KEY:
        return QdrantClient(
            url=settings.QDRANT_URL,
            api_key=settings.QDRANT_API_KEY,
        )
    else:
        return QdrantClient(url=settings.QDRANT_URL)


def ensure_collection_exists(collection_name: str, vector_size: int = 1536) -> None:
    """Ensure a Qdrant collection exists, create it if it doesn't."""
    client = get_qdrant_client()
    
    try:
        client.get_collection(collection_name)
    except Exception:
        # Collection doesn't exist, create it
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=vector_size,
                distance=Distance.COSINE,
            ),
        )

