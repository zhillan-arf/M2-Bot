"""Main entry point for the Discord Assistant Bot."""
import warnings

# Suppress Pydantic V1 compatibility warning from langchain on Python 3.14+
warnings.filterwarnings("ignore", message="Core Pydantic V1 functionality isn't compatible")

import asyncio
import logging
import sys
import os
import atexit
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from src.bot.discord_bot import DiscordAssistantBot
from src.bot.scheduler import ReminderScheduler
from config.settings import settings

# Configure logging
# Ensure bot.log is created in project root regardless of where script is run from
log_path = project_root / "bot.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(str(log_path)),
    ],
)

logger = logging.getLogger(__name__)

# Lock file to prevent multiple bot instances
LOCK_FILE = project_root / ".bot.lock"


def check_single_instance():
    """Ensure only one bot instance is running.
    
    Returns the PID to write to lock file, or raises if another instance exists.
    """
    current_pid = os.getpid()
    
    if LOCK_FILE.exists():
        try:
            old_pid = int(LOCK_FILE.read_text().strip())
            
            # Check if the old process is still running
            if sys.platform == "win32":
                import subprocess
                result = subprocess.run(
                    ["tasklist", "/FI", f"PID eq {old_pid}"],
                    capture_output=True,
                    text=True
                )
                if str(old_pid) in result.stdout:
                    logger.error(f"❌ Another bot instance is already running (PID: {old_pid})")
                    logger.error("Please stop the other instance before starting a new one.")
                    logger.error("You can kill it with: taskkill /F /PID " + str(old_pid))
                    sys.exit(1)
            else:
                # Unix-like systems
                try:
                    os.kill(old_pid, 0)  # Check if process exists
                    logger.error(f"❌ Another bot instance is already running (PID: {old_pid})")
                    logger.error("Please stop the other instance before starting a new one.")
                    logger.error(f"You can kill it with: kill {old_pid}")
                    sys.exit(1)
                except OSError:
                    pass  # Process doesn't exist, we can proceed
        except (ValueError, FileNotFoundError):
            pass  # Invalid or missing lock file, proceed
    
    # Write our PID to the lock file
    LOCK_FILE.write_text(str(current_pid))
    logger.info(f"Bot instance started with PID: {current_pid}")
    
    # Clean up lock file on exit
    def cleanup():
        try:
            if LOCK_FILE.exists():
                LOCK_FILE.unlink()
        except Exception:
            pass
    
    atexit.register(cleanup)
    return current_pid


async def main():
    """Main function to run the bot."""
    try:
        # Check for existing bot instance FIRST
        check_single_instance()
        
        # Validate settings
        settings.validate()
        
        # Create bot instance
        bot = DiscordAssistantBot()
        
        # Create and start scheduler
        scheduler = ReminderScheduler(bot)
        scheduler.start()
        
        # Run bot
        try:
            await bot.start(settings.DISCORD_BOT_TOKEN)
        except KeyboardInterrupt:
            logger.info("Received interrupt signal")
        finally:
            scheduler.stop()
            await bot.close()
    
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())

