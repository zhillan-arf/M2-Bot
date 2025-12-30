"""Supabase client initialization."""
from supabase import create_client, Client
from config.settings import settings


def get_supabase_client() -> Client:
    """Create and return a Supabase client instance."""
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)

