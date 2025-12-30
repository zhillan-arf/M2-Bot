"""Scheduler for task reminders."""
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
import discord
import logging
from config.settings import settings
from src.services.reminder_service import ReminderService

logger = logging.getLogger(__name__)


class ReminderScheduler:
    """Scheduler for task reminders."""
    
    def __init__(self, bot: discord.Client):
        self.bot = bot
        self.scheduler = AsyncIOScheduler(timezone=settings.TIMEZONE)
        self.reminder_service = ReminderService()
    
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
    
    async def send_today_reminder(self):
        """Send reminder for today's tasks, tagging users who have tasks."""
        tasks_by_user = self.reminder_service.get_today_reminders_by_user()
        
        # Find the chats channel in all guilds
        for guild in self.bot.guilds:
            channel = discord.utils.get(guild.text_channels, name="chats")
            if not channel:
                continue
            
            try:
                # Send individual reminders to each user
                for user_id, tasks in tasks_by_user.items():
                    if user_id == "unknown":
                        # Skip tasks without user_id
                        continue
                    
                    try:
                        user = await self.bot.fetch_user(int(user_id))
                        if not user:
                            continue
                        
                        message = self.reminder_service.format_user_reminder_message(tasks, period="today")
                        if message:
                            embed = self.reminder_service.create_reminder_embed(
                                message,
                                title="📋 Daily Task Reminder",
                            )
                            # Tag the user in the message
                            await channel.send(f"{user.mention}", embed=embed)
                    except (discord.NotFound, ValueError) as e:
                        logger.warning(f"Could not fetch user {user_id} for reminder: {e}")
                    except Exception as e:
                        logger.error(f"Error sending reminder to user {user_id} in {guild.name}: {e}")
            except Exception as e:
                logger.error(f"Error sending today reminder to {guild.name}: {e}")
    
    async def send_week_reminder(self):
        """Send reminder for this week's tasks, tagging users who have tasks."""
        tasks_by_user = self.reminder_service.get_week_reminders_by_user()
        
        # Find the chats channel in all guilds
        for guild in self.bot.guilds:
            channel = discord.utils.get(guild.text_channels, name="chats")
            if not channel:
                continue
            
            try:
                # Send individual reminders to each user
                for user_id, tasks in tasks_by_user.items():
                    if user_id == "unknown":
                        # Skip tasks without user_id
                        continue
                    
                    try:
                        user = await self.bot.fetch_user(int(user_id))
                        if not user:
                            continue
                        
                        message = self.reminder_service.format_user_reminder_message(tasks, period="week")
                        if message:
                            embed = self.reminder_service.create_reminder_embed(
                                message,
                                title="📋 Weekly Task Reminder",
                            )
                            # Tag the user in the message
                            await channel.send(f"{user.mention}", embed=embed)
                    except (discord.NotFound, ValueError) as e:
                        logger.warning(f"Could not fetch user {user_id} for reminder: {e}")
                    except Exception as e:
                        logger.error(f"Error sending reminder to user {user_id} in {guild.name}: {e}")
            except Exception as e:
                logger.error(f"Error sending week reminder to {guild.name}: {e}")

