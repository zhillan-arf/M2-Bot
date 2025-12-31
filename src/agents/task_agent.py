"""Task parsing and management agent."""
import json
from typing import Dict, Any, Optional, List
from langchain_core.messages import HumanMessage, SystemMessage
from src.llm.llm_factory import get_llm
from src.llm.prompts import TASK_PARSING_SYSTEM_PROMPT, TASK_DUPLICATE_CHECK_PROMPT, INTENT_CLASSIFICATION_PROMPT
from src.services.task_service import TaskService
from src.utils.date_utils import get_today, format_date
from src.utils.llm_utils import extract_json_from_response
from src.utils.llm_logger import log_intent_classification, log_task_parsing, log_duplicate_check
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
        
        # Parse tasks from message (returns a list)
        task_operations = await self._parse_task(message)
        
        if not task_operations:
            return {"action": "none", "message": None}
        
        # Process all task operations
        created_tasks = []
        updated_tasks = []
        duplicates = []
        overlaps = []
        unmatched_cancellations = []
        unmatched_completions = []
        
        for task_op in task_operations:
            # Defensive check: ensure task_op is a dict
            if not isinstance(task_op, dict):
                continue
            action = task_op.get("action")
            
            if action == "none":
                continue
            
            elif action == "update":
                # Try to find task by ID or description
                task_id = task_op.get("task_id")
                description = task_op.get("description")
                status = task_op.get("status")
                
                if task_id:
                    # Direct update by ID
                    updated_task = self.task_service.update_task_status(task_id, status)
                    if updated_task:
                        updated_tasks.append(updated_task)
                elif description:
                    # Try to find task by description using semantic search
                    # For cancellations and completions, use a lower threshold and search more results
                    is_status_update = status in ["dropped", "completed"]
                    search_limit = 3 if is_status_update else 1
                    similarity_threshold = 0.7 if is_status_update else 0.8
                    
                    similar_tasks = self.task_service.find_similar_tasks(description, limit=search_limit)
                    if similar_tasks and similar_tasks[0]["score"] >= similarity_threshold:
                        # Find a task that belongs to the user (or has no user_id for backwards compatibility)
                        task_to_update = None
                        for similar_task in similar_tasks:
                            if similar_task["score"] >= similarity_threshold:
                                task = similar_task["task"]
                                if task.user_id is None or task.user_id == user_id:
                                    task_to_update = task
                                    break
                        
                        if task_to_update:
                            updated_task = self.task_service.update_task_status(task_to_update.id, status)
                            if updated_task:
                                updated_tasks.append(updated_task)
                        else:
                            # No matching task found for this user
                            if status == "dropped":
                                unmatched_cancellations.append(description)
                            elif status == "completed":
                                unmatched_completions.append(description)
                            continue
                    else:
                        # No matching task found
                        if status == "dropped":
                            # For cancellations, don't create a new task
                            # Track it so we can inform the user
                            unmatched_cancellations.append(description)
                            continue
                        elif status == "completed":
                            # For completions, don't create a new task
                            # Track it so we can inform the user
                            unmatched_completions.append(description)
                            continue
                        else:
                            # For other updates, treat as new task creation
                            task = self.task_service.create_task(
                                description=description,
                                task_type=task_op.get("type", "personal"),
                                date_deadline=date.fromisoformat(task_op.get("date_deadline", format_date(get_today()))),
                                status=status or "wip",
                                user_id=user_id,
                            )
                            created_tasks.append(task)
            
            elif action == "create":
                description = task_op.get("description")
                if not description:
                    continue
                
                # Check for duplicates/overlaps
                similar_tasks = self.task_service.find_similar_tasks(description, limit=3)
                
                if similar_tasks and similar_tasks[0]["score"] > 0.85:
                    # Check if it's a duplicate or overlap
                    duplicate_check = await self._check_duplicate(
                        description,
                        similar_tasks[0]["task"].description,
                    )
                    
                    if duplicate_check["relationship"] == "duplicate":
                        duplicates.append({
                            "description": description,
                            "existing": similar_tasks[0]["task"].description,
                        })
                        continue
                    elif duplicate_check["relationship"] == "overlapping":
                        overlaps.append({
                            "description": description,
                            "existing": similar_tasks[0]["task"],
                            "merge_suggestion": duplicate_check.get("merge_suggestion", "N/A"),
                        })
                        continue
                
                # Create new task
                task = self.task_service.create_task(
                    description=description,
                    task_type=task_op.get("type", "personal"),
                    date_deadline=date.fromisoformat(task_op.get("date_deadline", format_date(get_today()))),
                    status=task_op.get("status", "wip"),
                    user_id=user_id,
                )
                created_tasks.append(task)
        
        # Build response message
        messages = []
        
        if created_tasks:
            if len(created_tasks) == 1:
                messages.append(f"✅ Task created: {created_tasks[0].description}")
            else:
                task_list = "\n".join([f"  • {task.description}" for task in created_tasks])
                messages.append(f"✅ Created {len(created_tasks)} tasks:\n{task_list}")
        
        if updated_tasks:
            if len(updated_tasks) == 1:
                messages.append(f"✅ Updated task: {updated_tasks[0].description}")
            else:
                task_list = "\n".join([f"  • {task.description}" for task in updated_tasks])
                messages.append(f"✅ Updated {len(updated_tasks)} tasks:\n{task_list}")
        
        if duplicates:
            dup_list = "\n".join([f"  • '{dup['description']}' (duplicate of: {dup['existing']})" for dup in duplicates])
            messages.append(f"⚠️ Skipped {len(duplicates)} duplicate task(s):\n{dup_list}")
        
        if overlaps:
            overlap_list = "\n".join([
                f"  • '{ov['description']}' (overlaps with: {ov['existing'].description})"
                for ov in overlaps
            ])
            messages.append(f"⚠️ Found {len(overlaps)} overlapping task(s):\n{overlap_list}")
        
        if unmatched_cancellations:
            cancel_list = "\n".join([f"  • '{desc}'" for desc in unmatched_cancellations])
            messages.append(f"⚠️ Could not find matching task(s) to cancel:\n{cancel_list}\n(These tasks may not exist or may have already been completed/dropped)")
        
        if unmatched_completions:
            completion_list = "\n".join([f"  • '{desc}'" for desc in unmatched_completions])
            messages.append(f"⚠️ Could not find matching task(s) to mark as completed:\n{completion_list}\n(These tasks may not exist or may have already been completed/dropped)")
        
        if messages:
            return {
                "action": "create" if created_tasks else "update" if updated_tasks else "none",
                "tasks": created_tasks + updated_tasks,
                "message": "\n".join(messages),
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
        intent_result = {"intent": "other", "period": None}
        
        if result:
            # Handle case where result might be a list instead of dict
            if isinstance(result, list):
                if len(result) > 0 and isinstance(result[0], dict):
                    intent_result = result[0]
            elif isinstance(result, dict):
                intent_result = result
        
        # Log the intent classification
        log_intent_classification(message, intent_result)
        return intent_result
    
    async def _parse_task(self, message: str) -> List[Dict[str, Any]]:
        """Use LLM to parse tasks from message. Returns a list of task operations."""
        messages = [
            SystemMessage(content=TASK_PARSING_SYSTEM_PROMPT),
            HumanMessage(content=f"User message: {message}\nToday's date: {format_date(get_today())}"),
        ]
        
        response = await self.llm.ainvoke(messages)
        content = response.content
        
        result = extract_json_from_response(content)
        parsed_tasks = []
        
        if result:
            # Expect a list of task operations
            if isinstance(result, list):
                # Filter out invalid entries and ensure all have required fields
                valid_tasks = []
                for task_op in result:
                    # Skip non-dict entries (strings, None, etc.)
                    if not isinstance(task_op, dict):
                        continue
                    if task_op.get("action") in ["create", "update", "none"]:
                        # Ensure required fields are present
                        if task_op.get("action") == "create":
                            if task_op.get("description"):
                                valid_tasks.append(task_op)
                        elif task_op.get("action") == "update":
                            if task_op.get("task_id") or task_op.get("description"):
                                valid_tasks.append(task_op)
                
                # Deduplicate tasks to avoid duplicate RAG searches
                # Key: (action, description, status) for updates, (action, description) for creates
                seen = set()
                deduplicated_tasks = []
                for task_op in valid_tasks:
                    action = task_op.get("action")
                    description = task_op.get("description", "").strip().lower()
                    status = task_op.get("status", "")
                    
                    if action == "update":
                        key = (action, description, status)
                    else:
                        key = (action, description)
                    
                    if key not in seen:
                        seen.add(key)
                        deduplicated_tasks.append(task_op)
                
                parsed_tasks = deduplicated_tasks
            elif isinstance(result, dict):
                # Legacy single-task format - convert to list
                if result.get("action") in ["create", "update", "none"]:
                    parsed_tasks = [result]
        
        # Log the task parsing result
        log_task_parsing(message, parsed_tasks)
        return parsed_tasks
    
    async def _check_duplicate(self, task1: str, task2: str) -> Dict[str, Any]:
        """Check if two tasks are duplicates or overlapping."""
        # Escape curly braces in task descriptions to prevent format() errors
        # Replace { with {{ and } with }} so they're treated as literal characters
        escaped_task1 = task1.replace("{", "{{").replace("}", "}}")
        escaped_task2 = task2.replace("{", "{{").replace("}", "}}")
        
        prompt = TASK_DUPLICATE_CHECK_PROMPT.format(
            task1_description=escaped_task1,
            task2_description=escaped_task2,
        )
        
        messages = [
            SystemMessage(content="You are a task comparison assistant."),
            HumanMessage(content=prompt),
        ]
        
        response = await self.llm.ainvoke(messages)
        content = response.content
        
        result = extract_json_from_response(content)
        check_result = {"relationship": "different", "merge_suggestion": None, "reason": "Could not parse"}
        
        if result:
            # Handle case where result might be a list instead of dict
            if isinstance(result, list):
                if len(result) > 0 and isinstance(result[0], dict):
                    check_result = result[0]
            elif isinstance(result, dict):
                check_result = result
            else:
                # Result is not a dict or list (might be a string or other type)
                check_result = {"relationship": "different", "merge_suggestion": None, "reason": "Invalid response format"}
        
        # Log the duplicate check result
        log_duplicate_check(task1, task2, check_result)
        return check_result
    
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

