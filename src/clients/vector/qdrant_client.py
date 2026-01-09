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


def ensure_collection_exists(collection_name: str, vector_size: int | None = None) -> None:
    """Ensure a Qdrant collection exists, create it if it doesn't.
    
    Args:
        collection_name: Name of the collection
        vector_size: Vector dimension size. If None, uses EMBEDDING_DIMENSION from settings.
    """
    if vector_size is None:
        vector_size = settings.EMBEDDING_DIMENSION
    
    client = get_qdrant_client()
    
    if not client.collection_exists(collection_name):
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=vector_size,
                distance=Distance.COSINE,
            ),
        )
        print(f"Created Qdrant collection: {collection_name} (dimension: {vector_size})")

