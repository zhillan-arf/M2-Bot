"""Task parsing and management agent."""
import json
from typing import Dict, Any, Optional
from langchain_core.messages import HumanMessage, SystemMessage
from src.llm.llm_factory import get_llm
from src.llm.prompts import TASK_PARSING_SYSTEM_PROMPT, TASK_DUPLICATE_CHECK_PROMPT, INTENT_CLASSIFICATION_PROMPT
from src.services.task_service import TaskService
from src.utils.date_utils import get_today, format_date
from src.utils.llm_utils import extract_json_from_response
from datetime import date


class TaskAgent:
    """Agent for parsing and managing tasks."""
    
    def __init__(self):
        self.llm = get_llm()
        self.task_service = TaskService()
    
    async def process_message(self, message: str, user_id: str, intent_result: Dict[str, Any] = None) -> Dict[str, Any]:
        """Process a user message to extract or update tasks.
        
        Args:
            message: The user's message
            user_id: The user's ID
            intent_result: Optional pre-classified intent result to avoid duplicate classification
        """
        # Classify intent using LLM if not provided
        if intent_result is None:
            intent_result = await self.classify_intent(message)
        
        # If it's a task query, handle it directly
        if intent_result and intent_result.get("intent") == "task_query":
            period = intent_result.get("period", "today")
            return await self._handle_task_query(message, period, user_id)
        
        # Parse task from message
        response = await self._parse_task(message)
        
        # Handle case where response might be a list instead of dict
        if isinstance(response, list):
            if len(response) > 0 and isinstance(response[0], dict):
                response = response[0]
            else:
                return {"action": "none", "message": None}
        
        # Ensure response is a dict
        if not isinstance(response, dict):
            return {"action": "none", "message": None}
        
        if response.get("action") == "none":
            return {"action": "none", "message": None}
        
        if response.get("action") == "update":
            # Update existing task
            task_id = response.get("task_id")
            status = response.get("status")
            if task_id and status:
                updated_task = self.task_service.update_task_status(task_id, status)
                return {
                    "action": "update",
                    "task": updated_task,
                    "message": f"✅ Updated task status to {status}",
                }
        
        if response.get("action") == "create":
            # Check for duplicates/overlaps
            description = response.get("description")
            similar_tasks = self.task_service.find_similar_tasks(description, limit=3)
            
            if similar_tasks and similar_tasks[0]["score"] > 0.85:
                # Check if it's a duplicate or overlap
                duplicate_check = await self._check_duplicate(
                    description,
                    similar_tasks[0]["task"].description,
                )
                
                if duplicate_check["relationship"] == "duplicate":
                    return {
                        "action": "duplicate",
                        "message": f"⚠️ This task appears to be a duplicate of: {similar_tasks[0]['task'].description}",
                    }
                elif duplicate_check["relationship"] == "overlapping":
                    return {
                        "action": "overlapping",
                        "message": f"⚠️ This task overlaps with: {similar_tasks[0]['task'].description}\n"
                                  f"Suggested merge: {duplicate_check.get('merge_suggestion', 'N/A')}\n"
                                  f"Should I merge them? (Reply 'yes' to merge)",
                        "existing_task": similar_tasks[0]["task"],
                        "new_task": response,
                    }
            
            # Create new task
            task = self.task_service.create_task(
                description=description,
                task_type=response.get("type", "personal"),
                date_deadline=date.fromisoformat(response.get("date_deadline", format_date(get_today()))),
                status=response.get("status", "wip"),
                user_id=user_id,
            )
            
            return {
                "action": "create",
                "task": task,
                "message": f"✅ Task created: {task.description}",
            }
        
        return {"action": "none", "message": None}
    
    async def classify_intent(self, message: str) -> Dict[str, Any]:
        """Classify user intent using LLM. Returns intent and period information."""
        messages = [
            SystemMessage(content=INTENT_CLASSIFICATION_PROMPT),
            HumanMessage(content=f"User message: {message}"),
        ]
        
        response = await self.llm.ainvoke(messages)
        content = response.content
        
        result = extract_json_from_response(content)
        if result:
            # Handle case where result might be a list instead of dict
            if isinstance(result, list):
                if len(result) > 0 and isinstance(result[0], dict):
                    return result[0]
                else:
                    return {"intent": "other", "period": None}
            elif isinstance(result, dict):
                return result
        
        # Fallback: default to "other" if parsing fails
        return {"intent": "other", "period": None}
    
    async def _parse_task(self, message: str) -> Dict[str, Any]:
        """Use LLM to parse task from message."""
        messages = [
            SystemMessage(content=TASK_PARSING_SYSTEM_PROMPT),
            HumanMessage(content=f"User message: {message}\nToday's date: {format_date(get_today())}"),
        ]
        
        response = await self.llm.ainvoke(messages)
        content = response.content
        
        result = extract_json_from_response(content)
        if result:
            # Handle case where result might be a list instead of dict
            if isinstance(result, list):
                if len(result) > 0 and isinstance(result[0], dict):
                    return result[0]
                else:
                    return {"action": "none"}
            elif isinstance(result, dict):
                return result
        
        return {"action": "none"}
    
    async def _check_duplicate(self, task1: str, task2: str) -> Dict[str, Any]:
        """Check if two tasks are duplicates or overlapping."""
        prompt = TASK_DUPLICATE_CHECK_PROMPT.format(
            task1_description=task1,
            task2_description=task2,
        )
        
        messages = [
            SystemMessage(content="You are a task comparison assistant."),
            HumanMessage(content=prompt),
        ]
        
        response = await self.llm.ainvoke(messages)
        content = response.content
        
        result = extract_json_from_response(content)
        if result:
            # Handle case where result might be a list instead of dict
            if isinstance(result, list):
                if len(result) > 0 and isinstance(result[0], dict):
                    return result[0]
                else:
                    return {"relationship": "different", "merge_suggestion": None, "reason": "Could not parse"}
            elif isinstance(result, dict):
                return result
        
        return {"relationship": "different", "merge_suggestion": None, "reason": "Could not parse"}
    
    async def _handle_task_query(self, message: str, period: str = "today", user_id: Optional[str] = None) -> Dict[str, Any]:
        """Handle queries about tasks.
        
        Args:
            message: The user's message
            period: Time period (today, week, all)
            user_id: Optional user ID to filter tasks
        """
        if period == "week":
            tasks = self.task_service.get_incomplete_tasks_this_week(user_id=user_id)
            return {
                "action": "query",
                "tasks": tasks,
                "period": "week",
            }
        elif period == "all":
            # For "all", we'll default to today for now
            # Can be extended to support all tasks if needed
            tasks = self.task_service.get_incomplete_tasks(get_today(), user_id=user_id)
            return {
                "action": "query",
                "tasks": tasks,
                "period": "today",
            }
        else:
            # Default to today
            tasks = self.task_service.get_incomplete_tasks(get_today(), user_id=user_id)
            return {
                "action": "query",
                "tasks": tasks,
                "period": "today",
            }

