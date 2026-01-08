"""Configuration management for the M2 Multi-Platform Assistant Bot."""
import os
from pathlib import Path
from typing import Literal
from dotenv import load_dotenv

# Load .env from project root (pkv2-extend directory)
# This file is in config/, so go up one level to get project root
project_root = Path(__file__).parent.parent
env_path = project_root / ".env"
load_dotenv(dotenv_path=env_path)


class Settings:
    """Application settings loaded from environment variables."""
    
    # Discord Configuration
    DISCORD_BOT_TOKEN: str = os.getenv("DISCORD_BOT_TOKEN", "")
    
    # Telegram Configuration
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    
    # Timezone for reminders
    TIMEZONE: str = os.getenv("TIMEZONE", "Asia/Jakarta")
    
    # Database Provider Configuration
    DB_PROVIDER: Literal["supabase", "postgres"] = os.getenv("DB_PROVIDER", "supabase")
    
    # Supabase Configuration (when DB_PROVIDER=supabase)
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "")
    
    # PostgreSQL Configuration (when DB_PROVIDER=postgres)
    POSTGRES_HOST: str = os.getenv("POSTGRES_HOST", "localhost")
    POSTGRES_PORT: int = int(os.getenv("POSTGRES_PORT", "5432"))
    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "")
    POSTGRES_DATABASE: str = os.getenv("POSTGRES_DATABASE", "m2bot")

    # OpenAI Configuration
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    
    # LLM Configuration
    LLM_PROVIDER: Literal["openai", "local"] = os.getenv("LLM_PROVIDER", "openai")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "gpt-5-nano")
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "")
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "not-needed")
    
    # Embedding Configuration
    EMBEDDING_PROVIDER: Literal["openai", "local"] = os.getenv("EMBEDDING_PROVIDER", "openai")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    EMBEDDING_BASE_URL: str = os.getenv("EMBEDDING_BASE_URL", "")
    EMBEDDING_API_KEY: str = os.getenv("EMBEDDING_API_KEY", "not-needed")
    EMBEDDING_DIMENSION: int = int(os.getenv("EMBEDDING_DIMENSION", "1536"))
    
    # Qdrant Configuration and Collection Names
    QDRANT_URL: str = os.getenv("QDRANT_URL", "")
    QDRANT_API_KEY: str = os.getenv("QDRANT_API_KEY", "")
    QDRANT_OBSERVATIONS_COLLECTION: str = "observations"
    
    # News Search Configuration (External Qdrant)
    NEWS_QDRANT_URL: str = os.getenv("NEWS_QDRANT_URL", "")
    NEWS_QDRANT_API_KEY: str = os.getenv("NEWS_QDRANT_API_KEY", "")
    NEWS_QDRANT_COLLECTION: str = os.getenv("NEWS_QDRANT_COLLECTION", "ima_knowledge_prod_online_news_ebbge_v2")
    
    # News Embedding Service (uses different model than main embedding service)
    NEWS_EMBEDDING_BASE_URL: str = os.getenv("NEWS_EMBEDDING_BASE_URL", "")
    NEWS_EMBEDDING_MODEL: str = os.getenv("NEWS_EMBEDDING_MODEL", "ebbge-v2")
    NEWS_EMBEDDING_API_KEY: str = os.getenv("NEWS_EMBEDDING_API_KEY", "not-needed")
    
    @classmethod
    def validate(cls) -> None:
        """Validate that all required settings are present.
        
        At least one bot token (Discord or Telegram) must be configured.
        Database and vector DB configuration is required based on provider.
        """
        missing = []
        
        # Qdrant is always required
        if not cls.QDRANT_URL:
            missing.append("QDRANT_URL")
        
        # Validate database configuration based on provider
        if cls.DB_PROVIDER == "supabase":
            if not cls.SUPABASE_URL:
                missing.append("SUPABASE_URL")
            if not cls.SUPABASE_KEY:
                missing.append("SUPABASE_KEY")
        elif cls.DB_PROVIDER == "postgres":
            if not cls.POSTGRES_USER:
                missing.append("POSTGRES_USER")
            if not cls.POSTGRES_PASSWORD:
                missing.append("POSTGRES_PASSWORD")
        
        # Validate embedding configuration based on provider
        if cls.EMBEDDING_PROVIDER == "openai":
            if not cls.OPENAI_API_KEY:
                missing.append("OPENAI_API_KEY")
        elif cls.EMBEDDING_PROVIDER == "local":
            if not cls.EMBEDDING_BASE_URL:
                missing.append("EMBEDDING_BASE_URL")
        
        # Validate LLM configuration based on provider
        if cls.LLM_PROVIDER == "openai":
            if not cls.OPENAI_API_KEY:
                missing.append("OPENAI_API_KEY")
        elif cls.LLM_PROVIDER == "local":
            if not cls.LLM_BASE_URL:
                missing.append("LLM_BASE_URL")
        
        if missing:
            # Remove duplicates while preserving order
            missing = list(dict.fromkeys(missing))
            raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
        
        # At least one bot token must be present
        if not cls.DISCORD_BOT_TOKEN and not cls.TELEGRAM_BOT_TOKEN:
            raise ValueError("At least one bot token must be configured: DISCORD_BOT_TOKEN or TELEGRAM_BOT_TOKEN")
    
    @classmethod
    def has_discord(cls) -> bool:
        """Check if Discord bot is configured."""
        return bool(cls.DISCORD_BOT_TOKEN)
    
    @classmethod
    def has_telegram(cls) -> bool:
        """Check if Telegram bot is configured."""
        return bool(cls.TELEGRAM_BOT_TOKEN)


settings = Settings()
