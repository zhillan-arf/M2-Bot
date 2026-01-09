"""Scheduler for task reminders across Discord and Telegram."""
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
import discord
import logging
from typing import Optional, TYPE_CHECKING
from config.settings import settings
from src.services.reminder_service import ReminderService
from src.clients.database.db_factory import get_db_client

if TYPE_CHECKING:
    from src.bot.telegram_bot import TelegramAssistantBot

logger = logging.getLogger(__name__)


class ReminderScheduler:
    """Scheduler for task reminders across platforms."""
    
    def __init__(self, discord_bot: Optional[discord.Client] = None, telegram_bot: Optional["TelegramAssistantBot"] = None):
        self.discord_bot = discord_bot
        self.telegram_bot = telegram_bot
        self.scheduler = AsyncIOScheduler(timezone=settings.TIMEZONE)
        self.reminder_service = ReminderService()
        self.db = get_db_client()
    
    def start(self):
        """Start the scheduler with all reminder jobs."""
        # Reminders at 9:00, 12:00, 15:00, 18:00, 21:00 for today's tasks
        for hour in [9, 12, 15, 18, 21]:
            self.scheduler.add_job(
                self.send_today_reminder,
                trigger=CronTrigger(hour=hour, minute=0),
                id=f"today_reminder_{hour}",
            )
        
        # Weekly reminder at 21:00
        self.scheduler.add_job(
            self.send_week_reminder,
            trigger=CronTrigger(hour=21, minute=0),
            id="week_reminder",
        )
        
        self.scheduler.start()
        logger.info("Reminder scheduler started")
    
    def stop(self):
        """Stop the scheduler."""
        self.scheduler.shutdown()
        logger.info("Reminder scheduler stopped")
    
    def _get_platform_user_ids(self, unified_user_id: str) -> dict:
        """Get platform-specific user IDs for a unified user ID.
        
        Returns:
            Dict with 'discord' and 'telegram' keys containing platform user IDs
        """
        result = (
            self.db.table("user_platforms")
            .select("platform, platform_user_id")
            .eq("user_id", unified_user_id)
            .execute()
        )
        
        platform_ids = {"discord": None, "telegram": None}
        for row in result.data or []:
            platform_ids[row["platform"]] = row["platform_user_id"]
        
        return platform_ids
    
    async def send_today_reminder(self):
        """Send reminder for today's tasks to all platforms."""
        tasks_by_user = self.reminder_service.get_today_reminders_by_user()
        
        for user_id, tasks in tasks_by_user.items():
            if user_id == "unknown":
                continue
            
            message = self.reminder_service.format_user_reminder_message(tasks, period="today")
            if not message:
                continue
            
            # Get platform-specific user IDs
            platform_ids = self._get_platform_user_ids(user_id)
            
            # Send to Discord if available
            if self.discord_bot and platform_ids["discord"]:
                await self._send_discord_reminder(
                    platform_ids["discord"],
                    message,
                    title="📋 Daily Task Reminder"
                )
            
            # Send to Telegram if available
            if self.telegram_bot and platform_ids["telegram"]:
                await self._send_telegram_reminder(
                    platform_ids["telegram"],
                    message
                )
    
    async def send_week_reminder(self):
        """Send reminder for this week's tasks to all platforms."""
        tasks_by_user = self.reminder_service.get_week_reminders_by_user()
        
        for user_id, tasks in tasks_by_user.items():
            if user_id == "unknown":
                continue
            
            message = self.reminder_service.format_user_reminder_message(tasks, period="week")
            if not message:
                continue
            
            # Get platform-specific user IDs
            platform_ids = self._get_platform_user_ids(user_id)
            
            # Send to Discord if available
            if self.discord_bot and platform_ids["discord"]:
                await self._send_discord_reminder(
                    platform_ids["discord"],
                    message,
                    title="📋 Weekly Task Reminder"
                )
            
            # Send to Telegram if available
            if self.telegram_bot and platform_ids["telegram"]:
                await self._send_telegram_reminder(
                    platform_ids["telegram"],
                    message
                )
    
    async def _send_discord_reminder(self, discord_user_id: str, message: str, title: str):
        """Send a reminder via Discord.
        
        Sends to the 'chats' channel in all guilds where the user is present.
        """
        try:
            user = await self.discord_bot.fetch_user(int(discord_user_id))
            if not user:
                return
            
            embed = self.reminder_service.create_reminder_embed(message, title=title)
            
            # Find the chats channel in all guilds
            for guild in self.discord_bot.guilds:
                channel = discord.utils.get(guild.text_channels, name="chats")
                if not channel:
                    continue
                
                # Check if user is in this guild
                member = guild.get_member(int(discord_user_id))
                if not member:
                    continue
                
                try:
                    await channel.send(f"{user.mention}", embed=embed)
                except Exception as e:
                    logger.error(f"Error sending Discord reminder to {guild.name}: {e}")
        
        except (discord.NotFound, ValueError) as e:
            logger.warning(f"Could not fetch Discord user {discord_user_id}: {e}")
        except Exception as e:
            logger.error(f"Error sending Discord reminder: {e}")
    
    async def _send_telegram_reminder(self, telegram_user_id: str, message: str):
        """Send a reminder via Telegram DM."""
        try:
            chat_id = int(telegram_user_id)
            await self.telegram_bot.application.bot.send_message(
                chat_id=chat_id,
                text=message,
                parse_mode="Markdown"
            )
        except Exception as e:
            logger.error(f"Error sending Telegram reminder to {telegram_user_id}: {e}")
