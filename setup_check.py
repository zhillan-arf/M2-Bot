"""Script to verify setup and configuration."""
import sys
import os
from pathlib import Path

# Fix Windows console encoding for emoji support
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

# Add project root to Python path
project_root = Path(__file__).parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

def check_environment():
    """Check if environment variables are set."""
    from dotenv import load_dotenv
    # Load .env from project root (same directory as this script)
    env_path = project_root / ".env"
    load_dotenv(dotenv_path=env_path)
    
    required_vars = [
        "DISCORD_BOT_TOKEN",
        "OPENAI_API_KEY",
        "SUPABASE_URL",
        "SUPABASE_KEY",
        "QDRANT_URL",
        "QDRANT_API_KEY",
    ]
    
    missing = []
    for var in required_vars:
        if not os.getenv(var):
            missing.append(var)
    
    if missing:
        print(f"❌ Missing environment variables: {', '.join(missing)}")
        print("Please set them in your .env file")
        return False
    
    print("✅ All required environment variables are set")
    return True

def check_imports():
    """Check if all required packages can be imported."""
    try:
        import discord
        import langchain
        import supabase
        import qdrant_client
        import apscheduler
        print("✅ All required packages are installed")
        return True
    except ImportError as e:
        print(f"❌ Missing package: {e}")
        print("Please run: uv pip install -r requirements.txt")
        return False

def check_config():
    """Check if configuration can be loaded."""
    try:
        from config.settings import settings
        settings.validate()
        print("✅ Configuration is valid")
        return True
    except Exception as e:
        print(f"❌ Configuration error: {e}")
        return False

def main():
    """Run all checks."""
    print("Running setup checks...\n")
    
    checks = [
        ("Package imports", check_imports),
        ("Environment variables", check_environment),
        ("Configuration", check_config),
    ]
    
    all_passed = True
    for name, check_func in checks:
        print(f"Checking {name}...")
        if not check_func():
            all_passed = False
        print()
    
    if all_passed:
        print("✅ All checks passed! You're ready to run the bot.")
        print("Run: python main.py")
    else:
        print("❌ Some checks failed. Please fix the issues above.")
        sys.exit(1)

if __name__ == "__main__":
    main()

