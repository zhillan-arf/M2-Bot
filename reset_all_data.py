"""
Reset script to clear all data from both Supabase and Qdrant.
Use this for a complete clean slate before testing.

Usage:
    python reset_all_data.py
    python reset_all_data.py --confirm  (skip confirmation prompt)
"""

import sys
from config.settings import settings
from src.clients.database.supabase_client import get_supabase_client
from src.clients.vector.qdrant_client import get_qdrant_client


def reset_supabase():
    """Truncate all tables in Supabase PostgreSQL."""
    print("\n📦 Resetting Supabase tables...")
    
    supabase = get_supabase_client()
    tables = ["tasks", "logs", "observations", "transactions"]
    
    for table in tables:
        try:
            # Delete all rows from the table
            supabase.table(table).delete().neq("id", "").execute()
            print(f"   ✓ Cleared table: {table}")
        except Exception as e:
            print(f"   ✗ Error clearing {table}: {e}")
    
    print("   Done!")


def reset_qdrant():
    """Delete and recreate Qdrant collections."""
    print("\n🔮 Resetting Qdrant collections...")
    
    qdrant = get_qdrant_client()
    collections = ["tasks", settings.QDRANT_OBSERVATIONS_COLLECTION]
    
    for collection in collections:
        try:
            # Check if collection exists
            exists = False
            try:
                qdrant.get_collection(collection)
                exists = True
            except Exception:
                pass
            
            if exists:
                qdrant.delete_collection(collection)
                print(f"   ✓ Deleted collection: {collection}")
            else:
                print(f"   - Collection '{collection}' does not exist (skipped)")
        except Exception as e:
            print(f"   ✗ Error deleting {collection}: {e}")
    
    print("   Done! (Collections will be auto-recreated on next use)")


def main():
    print("=" * 60)
    print("🧹 M2-BOT DATA RESET SCRIPT")
    print("=" * 60)
    print("\nThis will permanently delete ALL data from:")
    print("  • Supabase tables: tasks, logs, observations, transactions")
    print("  • Qdrant collections: tasks, observations")
    print("\n⚠️  THIS ACTION CANNOT BE UNDONE!")
    
    # Check for --confirm flag
    if "--confirm" not in sys.argv:
        try:
            confirm = input("\nType 'yes' to confirm: ").strip().lower()
            if confirm != "yes":
                print("\n❌ Aborted. No data was deleted.")
                return
        except KeyboardInterrupt:
            print("\n\n❌ Aborted. No data was deleted.")
            return
    else:
        print("\n--confirm flag detected, proceeding...")
    
    # Validate settings
    try:
        settings.validate()
    except ValueError as e:
        print(f"\n❌ Configuration error: {e}")
        print("Please check your .env file.")
        return
    
    # Perform reset
    reset_supabase()
    reset_qdrant()
    
    print("\n" + "=" * 60)
    print("✅ RESET COMPLETE! All data has been cleared.")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()

