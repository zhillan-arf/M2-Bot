"""Handler for chat/task management via tool calling.

This handler is platform-agnostic and works with both Discord and Telegram.
"""
from typing import Dict, Any, List, Optional
from langchain_core.messages import HumanMessage, SystemMessage
from src.llm.llm_factory import get_llm_with_tools
from src.llm.tools import CreateTask, UpdateTask, ListTasks, QueryObservation, ALL_CHAT_TOOLS
from src.agents.task_agent import TaskAgent
from src.agents.query_agent import QueryAgent
from src.utils.date_utils import format_date, get_today
from src.utils.response_utils import strip_thinking_tokens


CHAT_SYSTEM_PROMPT = """You are a helpful task management assistant. You help users manage their tasks and answer questions about stored observations.

Today's date is {today}.

You have access to these tools:
- CreateTask: Create new tasks with description, type (personal/company), and deadline
- UpdateTask: Modify existing tasks - can update description, type, deadline, and/or status (wip/completed/dropped)
- ListTasks: Query and list tasks for today, this week, or all time
- QueryObservation: Answer questions about stored observations (people, places, concepts)

IMPORTANT GUIDELINES:
1. When a user mentions multiple tasks, call CreateTask once for EACH task
2. When a user wants to mark a task as done/completed, use UpdateTask with new_status="completed"
3. When a user wants to cancel/drop a task, use UpdateTask with new_status="dropped"
4. When a user asks to change task details (deadline, description, type), use UpdateTask with the appropriate fields
5. When a user asks about their tasks, use ListTasks
6. When a user asks about a person, place, or concept, use QueryObservation
7. If the message doesn't require any action, respond conversationally without using tools

For UpdateTask, use search_description to describe the task you're looking for (the system will find it via semantic search).
Only set the fields you want to change - leave others as null.

Examples of UpdateTask usage:
- "I finished the Discord bot task" → UpdateTask(search_description="Discord bot", new_status="completed")
- "Change the deadline for the report to next Friday" → UpdateTask(search_description="report", new_deadline="2025-01-10")
- "Rename 'buy groceries' to 'buy groceries at Costco'" → UpdateTask(search_description="buy groceries", new_description="buy groceries at Costco")
- "The meeting is now a personal task" → UpdateTask(search_description="meeting", new_type="personal")
"""


class ChatHandler:
    """Handler for chat/task management using LLM tool calling.
    
    Platform-agnostic: works with both Discord and Telegram.
    """
    
    def __init__(self):
        self.task_agent = TaskAgent()
        self.query_agent = QueryAgent()
        # LLM with tools bound
        self.llm = get_llm_with_tools(ALL_CHAT_TOOLS)
    
    async def handle_message(self, content: str, user_id: str) -> Optional[str]:
        """Handle a chat message using tool calling.
        
        Args:
            content: The message text
            user_id: The unified user ID
            
        Returns:
            Response message or None
        """
        content = content.strip()
        
        # Format system prompt with today's date
        system_prompt = CHAT_SYSTEM_PROMPT.format(today=format_date(get_today()))
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=content),
        ]
        
        # Single LLM call with tools
        response = await self.llm.ainvoke(messages)
        
        # Check if the response contains tool calls
        if hasattr(response, 'tool_calls') and response.tool_calls:
            return await self._execute_tool_calls(response.tool_calls, user_id)
        
        # No tool calls - return the text response if any
        if response.content:
            # Strip DeepSeek-R1 <think> tokens if present
            return strip_thinking_tokens(response.content)
        
        return None
    
    async def _execute_tool_calls(self, tool_calls: List[Dict[str, Any]], user_id: str) -> str:
        """Execute tool calls and return aggregated response."""
        messages = []
        
        # Separate task tools from query tools
        task_tool_calls = []
        query_tool_calls = []
        
        for tool_call in tool_calls:
            tool_name = tool_call["name"]
            if tool_name in ["CreateTask", "UpdateTask", "ListTasks"]:
                task_tool_calls.append(tool_call)
            elif tool_name == "QueryObservation":
                query_tool_calls.append(tool_call)
        
        # Execute task tool calls
        if task_tool_calls:
            result = self.task_agent.execute_tool_calls(task_tool_calls, user_id)
            if result.get("message"):
                messages.append(result["message"])
        
        # Execute query tool calls
        for tool_call in query_tool_calls:
            tool_args = tool_call["args"]
            question = tool_args.get("question", "")
            if question:
                answer = await self.query_agent.answer_query(question)
                messages.append(answer)
        
        return "\n\n".join(messages) if messages else None
