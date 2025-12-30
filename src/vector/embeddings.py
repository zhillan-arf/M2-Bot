"""Embedding generation using LangChain."""
from typing import List
from langchain_openai import OpenAIEmbeddings
from config.settings import settings


def get_embedding_model():
    """Get embedding model instance."""
    return OpenAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        api_key=settings.OPENAI_API_KEY,
    )


async def generate_embeddings(texts: List[str]) -> List[List[float]]:
    """Generate embeddings for a list of texts."""
    embedding_model = get_embedding_model()
    return await embedding_model.aembed_documents(texts)


def generate_embedding(text: str) -> List[float]:
    """Generate embedding for a single text."""
    embedding_model = get_embedding_model()
    return embedding_model.embed_query(text)

