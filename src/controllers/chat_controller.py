"""Controller for chat/task management via tool calling.

This controller is platform-agnostic and works with both Discord and Telegram.
"""
from typing import Dict, Any, List, Optional
from langchain_core.messages import HumanMessage, SystemMessage
from src.clients.llm.llm_factory import get_llm_with_tools
from src.clients.llm.tools import CreateTask, UpdateTask, ListTasks, QueryObservation, SearchNews, ALL_CHAT_TOOLS
from src.executors.task_executor import TaskExecutor
from src.orchestrators.query_orchestrator import QueryOrchestrator
from src.orchestrators.news_orchestrator import NewsOrchestrator
from src.prompts.chat import CHAT_SYSTEM_PROMPT
from src.utils.date_utils import format_date, get_today
from src.utils.response_utils import strip_thinking_tokens
from src.utils.pipeline_logger import span
from config.settings import settings


class ChatController:
    """Controller for chat/task management using LLM tool calling.

    Platform-agnostic: works with both Discord and Telegram.
    """
    
    def __init__(self):
        self.task_executor = TaskExecutor()
        self.query_orchestrator = QueryOrchestrator()
        self.news_orchestrator = NewsOrchestrator()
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

        # Single LLM call with tools - track with span
        with span("chat.llm_tool_selection", "chat") as s:
            response = await self.llm.ainvoke(messages)

            # Extract tool call info for logging
            tool_calls = []
            if hasattr(response, 'tool_calls') and response.tool_calls:
                tool_calls = [tc["name"] for tc in response.tool_calls]

            s.set_attributes({
                "llm_provider": settings.LLM_PROVIDER,
                "llm_model": settings.LLM_MODEL,
                "prompt_name": "CHAT_SYSTEM_PROMPT",
                "tool_calls": tool_calls,
                "tool_call_count": len(tool_calls),
            })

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

        # Separate task tools from query tools and news tools
        task_tool_calls = []
        query_tool_calls = []
        news_tool_calls = []

        for tool_call in tool_calls:
            tool_name = tool_call["name"]
            if tool_name in ["CreateTask", "UpdateTask", "ListTasks"]:
                task_tool_calls.append(tool_call)
            elif tool_name == "QueryObservation":
                query_tool_calls.append(tool_call)
            elif tool_name == "SearchNews":
                news_tool_calls.append(tool_call)

        # Execute task tool calls
        if task_tool_calls:
            with span("chat.tool_execution", "task", {"tools": [tc["name"] for tc in task_tool_calls]}) as s:
                result = self.task_executor.execute_tool_calls(task_tool_calls, user_id)
                if result.get("message"):
                    messages.append(result["message"])
                s.set_attributes({"result_action": result.get("action", "unknown")})

        # Execute query tool calls
        for tool_call in query_tool_calls:
            tool_args = tool_call["args"]
            question = tool_args.get("question", "")
            if question:
                with span("chat.tool_execution", "query", {"tool": "QueryObservation"}) as s:
                    answer = await self.query_orchestrator.answer_query(question)
                    messages.append(answer)
                    s.set_attributes({"question_length": len(question)})

        # Execute news search tool calls
        for tool_call in news_tool_calls:
            tool_args = tool_call["args"]
            topics = tool_args.get("topics", [])

            # Backward compatibility: handle old single-topic format
            if not topics and tool_args.get("topic"):
                topics = [tool_args.get("topic")]

            if topics:
                # News agent has its own internal span tracking
                news_response = await self.news_orchestrator.search_and_summarize(
                    topics=topics,
                    time_scope=tool_args.get("time_scope", "today"),
                    days_back=tool_args.get("days_back"),
                    entities=tool_args.get("entities"),
                    language=tool_args.get("language", "id"),
                    extract_statements=tool_args.get("extract_statements", False),
                    original_query=tool_args.get("original_query", ""),
                )
                messages.append(news_response)

        return "\n\n".join(messages) if messages else None
