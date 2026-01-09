"""Reminder service for scheduled task reminders."""
from datetime import date, datetime
from typing import List, Dict, Set
from src.repositories.task_repository import TaskRepository
from src.utils.date_utils import get_today, get_week_start, get_week_end, format_date
import discord


class ReminderService:
    """Service for generating task reminders."""
    
    def __init__(self):
        self.task_repository = TaskRepository()
    
    def get_today_reminder_message(self) -> str:
        """Generate reminder message for today's incomplete tasks."""
        today = get_today()
        tasks = self.task_repository.get_incomplete_tasks(today)
        
        if not tasks:
            return f"✅ No incomplete tasks for today ({format_date(today)})!"
        
        message = f"📋 **Tasks for Today ({format_date(today)})**\n\n"
        for i, task in enumerate(tasks, 1):
            status_emoji = "🔄" if task.status == "wip" else "⏳"
            message += f"{i}. {status_emoji} **{task.description}**\n"
            message += f"   Type: {task.type} | Deadline: {format_date(task.date_deadline)}\n\n"
        
        return message
    
    def get_today_reminders_by_user(self) -> Dict[str, List]:
        """Get today's incomplete tasks grouped by user ID.
        
        Returns:
            Dictionary mapping user_id to list of tasks
        """
        today = get_today()
        tasks = self.task_repository.get_incomplete_tasks(today)
        
        tasks_by_user: Dict[str, List] = {}
        for task in tasks:
            user_id = task.user_id or "unknown"
            if user_id not in tasks_by_user:
                tasks_by_user[user_id] = []
            tasks_by_user[user_id].append(task)
        
        return tasks_by_user
    
    def get_week_reminders_by_user(self) -> Dict[str, List]:
        """Get this week's incomplete tasks grouped by user ID.
        
        Returns:
            Dictionary mapping user_id to list of tasks
        """
        tasks = self.task_repository.get_incomplete_tasks_this_week()
        
        tasks_by_user: Dict[str, List] = {}
        for task in tasks:
            user_id = task.user_id or "unknown"
            if user_id not in tasks_by_user:
                tasks_by_user[user_id] = []
            tasks_by_user[user_id].append(task)
        
        return tasks_by_user
    
    def format_user_reminder_message(self, tasks: List, period: str = "today") -> str:
        """Format reminder message for a specific user's tasks.
        
        Args:
            tasks: List of tasks for the user
            period: Time period (today or week)
        """
        if not tasks:
            return None
        
        if period == "today":
            today = get_today()
            message = f"📋 **Your Tasks for Today ({format_date(today)})**\n\n"
            for i, task in enumerate(tasks, 1):
                status_emoji = "🔄" if task.status == "wip" else "⏳"
                message += f"{i}. {status_emoji} **{task.description}**\n"
                message += f"   Type: {task.type} | Deadline: {format_date(task.date_deadline)}\n\n"
        else:  # week
            week_start = get_week_start()
            week_end = get_week_end()
            message = f"📋 **Your Tasks for This Week ({format_date(week_start)} to {format_date(week_end)})**\n\n"
            
            # Group by date
            tasks_by_date = {}
            for task in tasks:
                deadline_str = format_date(task.date_deadline)
                if deadline_str not in tasks_by_date:
                    tasks_by_date[deadline_str] = []
                tasks_by_date[deadline_str].append(task)
            
            for deadline_str in sorted(tasks_by_date.keys()):
                message += f"**{deadline_str}**\n"
                for task in tasks_by_date[deadline_str]:
                    message += f"  • {task.description} ({task.type})\n"
                message += "\n"
        
        return message
    
    def get_week_reminder_message(self) -> str:
        """Generate reminder message for this week's incomplete tasks."""
        week_start = get_week_start()
        week_end = get_week_end()
        tasks = self.task_repository.get_incomplete_tasks_this_week()
        
        if not tasks:
            return f"✅ No incomplete tasks for this week ({format_date(week_start)} to {format_date(week_end)})!"
        
        message = f"📋 **Tasks for This Week ({format_date(week_start)} to {format_date(week_end)})**\n\n"
        
        # Group by date
        tasks_by_date = {}
        for task in tasks:
            deadline_str = format_date(task.date_deadline)
            if deadline_str not in tasks_by_date:
                tasks_by_date[deadline_str] = []
            tasks_by_date[deadline_str].append(task)
        
        for deadline_str in sorted(tasks_by_date.keys()):
            message += f"**{deadline_str}**\n"
            for task in tasks_by_date[deadline_str]:
                message += f"  • {task.description} ({task.type})\n"
            message += "\n"
        
        return message
    
    def create_reminder_embed(self, message: str, title: str = "Task Reminder") -> discord.Embed:
        """Create a Discord embed for reminders."""
        embed = discord.Embed(
            title=title,
            description=message,
            color=discord.Color.blue(),
            timestamp=datetime.now(),
        )
        return embed

