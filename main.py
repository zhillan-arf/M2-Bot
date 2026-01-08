"""Main entry point for the Multi-Platform Assistant Bot (Discord + Telegram)."""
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
    """Main function to run the bot(s)."""
    try:
        # Check for existing bot instance FIRST
        check_single_instance()
        
        # Validate settings
        settings.validate()
        
        discord_bot = None
        telegram_bot = None
        scheduler = None
        
        # Initialize Discord bot if configured
        if settings.has_discord():
            from src.bot.discord_bot import DiscordAssistantBot
            discord_bot = DiscordAssistantBot()
            logger.info("Discord bot initialized")
        
        # Initialize Telegram bot if configured
        if settings.has_telegram():
            from src.bot.telegram_bot import TelegramAssistantBot
            telegram_bot = TelegramAssistantBot()
            logger.info("Telegram bot initialized")
        
        # Create and start scheduler (uses Discord bot for reminders if available)
        if discord_bot:
            from src.bot.scheduler import ReminderScheduler
            scheduler = ReminderScheduler(discord_bot, telegram_bot)
            scheduler.start()
        
        # Build list of bot tasks
        tasks = []
        
        if discord_bot:
            async def run_discord():
                try:
                    await discord_bot.start(settings.DISCORD_BOT_TOKEN)
                except asyncio.CancelledError:
                    logger.info("Discord bot task cancelled")
            tasks.append(run_discord())
        
        if telegram_bot:
            async def run_telegram():
                try:
                    await telegram_bot.start()
                    # Keep running until cancelled
                    while True:
                        await asyncio.sleep(1)
                except asyncio.CancelledError:
                    logger.info("Telegram bot task cancelled")
            tasks.append(run_telegram())
        
        if not tasks:
            logger.error("No bots configured. Set DISCORD_BOT_TOKEN and/or TELEGRAM_BOT_TOKEN.")
            sys.exit(1)
        
        # Run all bots concurrently
        try:
            logger.info(f"Starting {len(tasks)} bot(s)...")
            await asyncio.gather(*tasks)
        except KeyboardInterrupt:
            logger.info("Received interrupt signal")
        finally:
            # Cleanup
            if scheduler:
                scheduler.stop()
            if telegram_bot:
                await telegram_bot.stop()
            if discord_bot:
                await discord_bot.close()
            logger.info("All bots stopped")
    
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Shutdown complete")

