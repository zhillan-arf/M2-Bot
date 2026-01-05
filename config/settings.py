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
    
    # Supabase Configuration
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "")

    # OpenAI Configuration
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    
    # LLM Configuration
    LLM_PROVIDER: Literal["openai", "local"] = os.getenv("LLM_PROVIDER", "openai")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "gpt-5-nano")
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "")
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "not-needed")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    
    # Qdrant Configuration and Collection Names
    QDRANT_URL: str = os.getenv("QDRANT_URL", "")
    QDRANT_API_KEY: str = os.getenv("QDRANT_API_KEY", "")
    QDRANT_OBSERVATIONS_COLLECTION: str = "observations"
    
    @classmethod
    def validate(cls) -> None:
        """Validate that all required settings are present.
        
        At least one bot token (Discord or Telegram) must be configured.
        OpenAI API key is always required (for embeddings).
        """
        # Core services are always required (OpenAI for embeddings, even with local LLM)
        core_required = [
            "OPENAI_API_KEY",
            "SUPABASE_URL",
            "SUPABASE_KEY",
            "QDRANT_URL",
        ]
        missing = [key for key in core_required if not getattr(cls, key)]
        if missing:
            raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
        
        # Validate local LLM provider requirements
        if cls.LLM_PROVIDER == "local":
            if not cls.LLM_BASE_URL:
                raise ValueError("LLM_BASE_URL is required when LLM_PROVIDER is 'local'")
        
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

