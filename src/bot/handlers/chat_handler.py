"""Handler for chat/task management via tool calling.

This handler is platform-agnostic and works with both Discord and Telegram.
"""
from typing import Dict, Any, List, Optional
from langchain_core.messages import HumanMessage, SystemMessage
from src.llm.llm_factory import get_llm_with_tools
from src.llm.tools import CreateTask, UpdateTask, ListTasks, QueryObservation, SearchNews, ALL_CHAT_TOOLS
from src.agents.task_agent import TaskAgent
from src.agents.query_agent import QueryAgent
from src.agents.news_agent import NewsAgent
from src.utils.date_utils import format_date, get_today
from src.utils.response_utils import strip_thinking_tokens


CHAT_SYSTEM_PROMPT = """You are a helpful task management assistant. You help users manage their tasks, answer questions about stored observations, and search for news.

Today's date is {today}.

You have access to these tools:
- CreateTask: Create new tasks with description, type (personal/company), and deadline
- UpdateTask: Modify existing tasks - can update description, type, deadline, and/or status (wip/completed/dropped)
- ListTasks: Query and list tasks for today, this week, or all time
- QueryObservation: Answer questions about stored observations (people, places, concepts)
- SearchNews: Search for news articles with multi-faceted filtering. Parameters:
  * topics (required): List of search topics - extract ALL relevant aspects from the query
  * entities (optional): List of person, organization, or LOCATION names to filter by. Use for specific people, organizations, cities, regions, or places mentioned in the query.
  * time_scope: "today", "week", or "custom"
  * days_back: Number of days (1-30) when time_scope="custom"
  * language: "id" (Indonesian, default), "en" (English), or "all"
  * extract_statements: Set True when user asks for quotes, comments, or "what did X say"
  * original_query: ALWAYS include the user's exact question verbatim

IMPORTANT GUIDELINES:
1. When a user mentions multiple tasks, call CreateTask once for EACH task
2. When a user wants to mark a task as done/completed, use UpdateTask with new_status="completed"
3. When a user wants to cancel/drop a task, use UpdateTask with new_status="dropped"
4. When a user asks to change task details (deadline, description, type), use UpdateTask with the appropriate fields
5. When a user asks about their tasks, use ListTasks
6. When a user asks about a person, place, or concept, use QueryObservation
7. When a user asks about NEWS or CURRENT EVENTS:
   - Extract ALL topics mentioned into the topics list
   - If they mention specific people, organizations, or LOCATIONS (cities, regions, places), add them to entities
   - If they ask about quotes/comments/statements, set extract_statements=True
   - ALWAYS include original_query with the user's exact question
   - If they DON'T provide any topic, ask them to specify (do not use any tool)
8. If the message doesn't require any action, respond conversationally without using tools

For UpdateTask, use search_description to describe the task you're looking for (the system will find it via semantic search).
Only set the fields you want to change - leave others as null.

Examples of UpdateTask usage:
- "I finished the Discord bot task" → UpdateTask(search_description="Discord bot", new_status="completed")
- "Change the deadline for the report to next Friday" → UpdateTask(search_description="report", new_deadline="2025-01-10")
- "Rename 'buy groceries' to 'buy groceries at Costco'" → UpdateTask(search_description="buy groceries", new_description="buy groceries at Costco")
- "The meeting is now a personal task" → UpdateTask(search_description="meeting", new_type="personal")

Examples of SearchNews usage:
- "Ada berita apa tentang masalah RAPBN 2026 dan komentar Menteri Purbaya?"
  → SearchNews(topics=["RAPBN 2026", "masalah anggaran"], entities=["Purbaya"], time_scope="today", extract_statements=True, original_query="Ada berita apa tentang masalah RAPBN 2026 dan komentar Menteri Purbaya?")

- "Minggu ini ada berita apa tentang ekonomi Indonesia?"
  → SearchNews(topics=["ekonomi Indonesia"], time_scope="week", original_query="Minggu ini ada berita apa tentang ekonomi Indonesia?")

- "Apa kata DPR tentang kenaikan pajak 10 hari terakhir?"
  → SearchNews(topics=["kenaikan pajak"], entities=["DPR"], time_scope="custom", days_back=10, extract_statements=True, original_query="Apa kata DPR tentang kenaikan pajak 10 hari terakhir?")

- "Berita terbaru tentang Prabowo dan kebijakan ekonomi dalam bahasa Inggris"
  → SearchNews(topics=["Prabowo", "kebijakan ekonomi"], entities=["Prabowo"], language="en", original_query="Berita terbaru tentang Prabowo dan kebijakan ekonomi dalam bahasa Inggris")

- "Ada berita tentang masalah sampah di Tangerang Selatan?"
  → SearchNews(topics=["masalah sampah"], entities=["Tangerang Selatan"], time_scope="today", original_query="Ada berita tentang masalah sampah di Tangerang Selatan?")

- "Banjir di Jakarta minggu ini"
  → SearchNews(topics=["banjir"], entities=["Jakarta"], time_scope="week", original_query="Banjir di Jakarta minggu ini")

- "Ada berita apa?" → Do NOT use SearchNews, ask user to specify a topic
"""


class ChatHandler:
    """Handler for chat/task management using LLM tool calling.
    
    Platform-agnostic: works with both Discord and Telegram.
    """
    
    def __init__(self):
        self.task_agent = TaskAgent()
        self.query_agent = QueryAgent()
        self.news_agent = NewsAgent()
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
        
        # Execute news search tool calls
        for tool_call in news_tool_calls:
            tool_args = tool_call["args"]
            topics = tool_args.get("topics", [])

            # Backward compatibility: handle old single-topic format
            if not topics and tool_args.get("topic"):
                topics = [tool_args.get("topic")]

            if topics:
                news_response = await self.news_agent.search_and_summarize(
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
