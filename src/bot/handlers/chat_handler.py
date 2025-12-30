"""Handler for the 'chats' channel - task parsing and queries."""
import discord
from src.agents.task_agent import TaskAgent
from src.agents.query_agent import QueryAgent
from src.utils.date_utils import format_date, get_today, get_week_start, get_week_end


class ChatHandler:
    """Handler for the chats channel."""
    
    def __init__(self):
        self.task_agent = TaskAgent()
        self.query_agent = QueryAgent()
    
    async def handle_message(self, message: discord.Message) -> str:
        """Handle a message in the chats channel."""
        content = message.content.strip()
        
        # Classify intent once using TaskAgent's intent classification
        intent_result = await self.task_agent.classify_intent(content)
        
        # Check if it's a query about observations
        if intent_result and intent_result.get("intent") == "observation_query":
            response = await self.query_agent.answer_query(content)
            return response
        
        # Process as task-related message, passing intent_result to avoid duplicate classification
        # Handle both "task_create", "task_update", and "mixed" intents
        result = await self.task_agent.process_message(content, str(message.author.id), intent_result)
        
        if result.get("action") == "query":
            return self._format_task_list(result.get("tasks", []), result.get("period", "today"))
        elif result.get("action") == "create":
            return result.get("message", "Task created")
        elif result.get("action") == "update":
            return result.get("message", "Task updated")
        elif result.get("action") == "duplicate":
            return result.get("message", "Duplicate task detected")
        elif result.get("action") == "overlapping":
            return result.get("message", "Overlapping task detected")
        elif result.get("message"):
            # Return message even if action is "none" (e.g., unmatched completions/cancellations)
            return result.get("message")
        else:
            return None  # No action needed
    
    def _format_task_list(self, tasks: list, period: str) -> str:
        """Format a list of tasks for display."""
        if not tasks:
            if period == "today":
                return f"✅ No incomplete tasks for today ({format_date(get_today())})!"
            else:
                week_start = get_week_start()
                week_end = get_week_end()
                return f"✅ No incomplete tasks for this week ({format_date(week_start)} to {format_date(week_end)})!"
        
        if period == "today":
            message = f"📋 **Tasks for Today ({format_date(get_today())})**\n\n"
        else:
            week_start = get_week_start()
            week_end = get_week_end()
            message = f"📋 **Tasks for This Week ({format_date(week_start)} to {format_date(week_end)})**\n\n"
        
        for i, task in enumerate(tasks, 1):
            message += f"{i}. **{task.description}**\n"
            message += f"   Type: {task.type} | Deadline: {format_date(task.date_deadline)} | Status: {task.status}\n\n"
        
        return message

