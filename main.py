"""Main entry point for the Discord Assistant Bot."""
import asyncio
import logging
import sys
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


async def main():
    """Main function to run the bot."""
    try:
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

