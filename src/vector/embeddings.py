"""Embedding generation using LangChain with configurable providers."""
from typing import List
from langchain_openai import OpenAIEmbeddings
from config.settings import settings


def get_embedding_model() -> OpenAIEmbeddings:
    """Get embedding model instance based on configured provider.
    
    Supports both OpenAI API and local OpenAI-compatible endpoints
    (e.g., vLLM, text-embeddings-inference).
    
    Returns:
        OpenAIEmbeddings instance configured for the selected provider
    """
    if settings.EMBEDDING_PROVIDER == "openai":
        return OpenAIEmbeddings(
            model=settings.EMBEDDING_MODEL,
            api_key=settings.OPENAI_API_KEY,
        )
    elif settings.EMBEDDING_PROVIDER == "local":
        return OpenAIEmbeddings(
            model=settings.EMBEDDING_MODEL,
            base_url=settings.EMBEDDING_BASE_URL,
            api_key=settings.EMBEDDING_API_KEY,
            check_embedding_ctx_length=False,  # Skip tokenization for non-OpenAI services
        )
    else:
        raise ValueError(f"Unknown embedding provider: {settings.EMBEDDING_PROVIDER}")


async def generate_embeddings(texts: List[str]) -> List[List[float]]:
    """Generate embeddings for a list of texts."""
    embedding_model = get_embedding_model()
    return await embedding_model.aembed_documents(texts)


def generate_embedding(text: str) -> List[float]:
    """Generate embedding for a single text."""
    embedding_model = get_embedding_model()
    return embedding_model.embed_query(text)
