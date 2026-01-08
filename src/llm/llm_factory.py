"""LLM factory for creating LLM instances with abstraction."""
from typing import List, Protocol, Type
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI
from pydantic import BaseModel
from config.settings import settings


class LLMProvider(Protocol):
    """Protocol for LLM providers."""
    
    def get_chat_model(self) -> BaseChatModel:
        """Get a chat model instance."""
        ...


class OpenAIProvider:
    """OpenAI LLM provider."""
    
    def get_chat_model(self) -> BaseChatModel:
        """Get OpenAI chat model."""
        return ChatOpenAI(
            model=settings.LLM_MODEL,
            temperature=0.7,
            api_key=settings.OPENAI_API_KEY,
        )


class LocalLLMProvider:
    """Local LLM provider for on-premise models (e.g., DeepSeek-R1 via vLLM).
    
    Uses OpenAI-compatible API with optional API key authentication.
    """
    
    def __init__(self, base_url: str, model: str, api_key: str = "not-needed"):
        """Initialize local LLM provider.
        
        Args:
            base_url: The base URL of the local LLM server (e.g., http://localhost:8000/v1)
            model: The model name to use
            api_key: API key for authentication (use with vLLM's --api-key flag)
        """
        self.base_url = base_url
        self.model = model
        self.api_key = api_key
    
    def get_chat_model(self) -> BaseChatModel:
        """Get local chat model using OpenAI-compatible API."""
        return ChatOpenAI(
            model=self.model,
            base_url=self.base_url,
            api_key=self.api_key,
            temperature=0.7,
        )


def get_llm() -> BaseChatModel:
    """Get LLM instance based on configured provider."""
    if settings.LLM_PROVIDER == "openai":
        provider = OpenAIProvider()
        return provider.get_chat_model()
    elif settings.LLM_PROVIDER == "local":
        if not settings.LLM_BASE_URL:
            raise ValueError("LLM_BASE_URL is required when using local LLM provider")
        provider = LocalLLMProvider(
            base_url=settings.LLM_BASE_URL,
            model=settings.LLM_MODEL,
            api_key=settings.LLM_API_KEY,
        )
        return provider.get_chat_model()
    else:
        raise ValueError(f"Unknown LLM provider: {settings.LLM_PROVIDER}")


def get_llm_with_tools(tools: List[Type[BaseModel]]) -> BaseChatModel:
    """Get LLM instance with tools bound for tool calling.
    
    Args:
        tools: List of Pydantic model classes defining the tools
        
    Returns:
        LLM instance with tools bound
    """
    llm = get_llm()
    return llm.bind_tools(tools)

