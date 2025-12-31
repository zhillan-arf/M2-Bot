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
    """Local LLM provider (for future on-premise models)."""
    
    def __init__(self, base_url: str, model: str):
        """Initialize local LLM provider."""
        self.base_url = base_url
        self.model = model
    
    def get_chat_model(self) -> BaseChatModel:
        """Get local chat model using OpenAI-compatible API."""
        return ChatOpenAI(
            model=self.model,
            base_url=self.base_url,
            api_key="not-needed",
            temperature=0.7,
        )


def get_llm() -> BaseChatModel:
    """Get LLM instance based on configured provider."""
    if settings.LLM_PROVIDER == "openai":
        provider = OpenAIProvider()
        return provider.get_chat_model()
    elif settings.LLM_PROVIDER == "local":
        # For future implementation - would need base_url in settings
        raise NotImplementedError("Local LLM provider not yet configured")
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

