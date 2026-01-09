"""Database factory for creating database client instances based on configuration."""
from typing import Union

from config.settings import settings
from src.clients.database.supabase_client import SupabaseClientWrapper
from src.clients.database.postgres_client import PostgresClient


# Type alias for database clients
DatabaseClientType = Union[SupabaseClientWrapper, PostgresClient]

# Singleton instance cache
_db_client: DatabaseClientType | None = None


def get_db_client() -> DatabaseClientType:
    """Get database client instance based on configured provider.
    
    Returns a singleton instance of the appropriate database client
    based on the DB_PROVIDER setting.
    
    Returns:
        Database client (either Supabase or PostgreSQL)
        
    Raises:
        ValueError: If DB_PROVIDER is not recognized
    """
    global _db_client
    
    if _db_client is not None:
        return _db_client
    
    if settings.DB_PROVIDER == "supabase":
        _db_client = SupabaseClientWrapper()
    elif settings.DB_PROVIDER == "postgres":
        _db_client = PostgresClient()
    else:
        raise ValueError(f"Unknown database provider: {settings.DB_PROVIDER}")
    
    return _db_client


def reset_db_client() -> None:
    """Reset the database client singleton.
    
    Useful for testing or when configuration changes.
    """
    global _db_client
    _db_client = None

