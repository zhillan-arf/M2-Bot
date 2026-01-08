"""Supabase client wrapper matching the database interface.

The Supabase client already provides a compatible interface, so this is mostly
a thin wrapper to ensure type compatibility with the DatabaseClient protocol.
"""
from supabase import create_client, Client
from config.settings import settings


class SupabaseClientWrapper:
    """Wrapper around Supabase client to match DatabaseClient interface.
    
    Supabase's client already provides a compatible query builder interface,
    so this wrapper just ensures consistent instantiation.
    """
    
    def __init__(self):
        self._client: Client = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
    
    def table(self, name: str):
        """Get a table client for the specified table.
        
        Supabase's table() method returns a query builder that's already
        compatible with our interface.
        """
        return self._client.table(name)


def get_supabase_client() -> SupabaseClientWrapper:
    """Create and return a Supabase client wrapper instance."""
    return SupabaseClientWrapper()
