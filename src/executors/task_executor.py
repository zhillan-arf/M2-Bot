"""Task executor for tool-based task management."""
from typing import Dict, Any, Optional, List
from datetime import date
from src.repositories.task_repository import TaskRepository
from src.utils.date_utils import get_today, format_date, get_week_start, get_week_end
from src.clients.llm.tools import CreateTask, UpdateTask, ListTasks


# Similarity threshold for task matching (vector-only duplicate detection)
SIMILARITY_THRESHOLD = 0.85


class TaskExecutor:
    """Executor for task-related tool calls."""
    
    def __init__(self):
        self.task_repository = TaskRepository()
    
    def execute_create_task(self, tool_call: CreateTask, user_id: str) -> Dict[str, Any]:
        """Execute a create_task tool call.
        
        Args:
            tool_call: The CreateTask tool call with task details
            user_id: The user's Discord ID
            
        Returns:
            Result dict with action, task, and message
        """
        description = tool_call.description
        task_type = tool_call.task_type
        deadline_str = tool_call.deadline
        
        # Parse deadline
        try:
            deadline = date.fromisoformat(deadline_str)
        except ValueError:
            deadline = get_today()
        
        # Check for duplicates using vector similarity only (no LLM call)
        similar_tasks = self.task_repository.find_similar_tasks(description, limit=1)
        
        if similar_tasks and similar_tasks[0]["score"] > SIMILARITY_THRESHOLD:
            existing_task = similar_tasks[0]["task"]
            # Check if it belongs to the same user
            if existing_task.user_id is None or existing_task.user_id == user_id:
                return {
                    "action": "duplicate",
                    "task": None,
                    "message": f"⚠️ Similar task already exists: '{existing_task.description}'"
                }
        
        # Create the task
        task = self.task_repository.create_task(
            description=description,
            task_type=task_type,
            date_deadline=deadline,
            status="wip",
            user_id=user_id,
        )
        
        return {
            "action": "create",
            "task": task,
            "message": f"✅ Task created: {task.description}"
        }
    
    def execute_update_task(self, tool_call: UpdateTask, user_id: str) -> Dict[str, Any]:
        """Execute an update_task tool call.
        
        Args:
            tool_call: The UpdateTask tool call with update details
            user_id: The user's Discord ID
            
        Returns:
            Result dict with action, task, and message
        """
        search_description = tool_call.search_description
        
        # Find task by semantic search
        similar_tasks = self.task_repository.find_similar_tasks(search_description, limit=3)
        
        # Find best matching task for this user
        task_to_update = None
        for similar_task in similar_tasks:
            if similar_task["score"] >= 0.7:  # Lower threshold for updates
                task = similar_task["task"]
                if task.user_id is None or task.user_id == user_id:
                    task_to_update = task
                    break
        
        if not task_to_update:
            return {
                "action": "not_found",
                "task": None,
                "message": f"⚠️ Could not find task matching: '{search_description}'"
            }
        
        # Build update fields
        new_description = tool_call.new_description
        new_type = tool_call.new_type
        new_deadline = None
        if tool_call.new_deadline:
            try:
                new_deadline = date.fromisoformat(tool_call.new_deadline)
            except ValueError:
                pass
        new_status = tool_call.new_status
        
        # Apply updates
        updated_task = self.task_repository.update_task(
            task_id=task_to_update.id,
            description=new_description,
            task_type=new_type,
            date_deadline=new_deadline,
            status=new_status,
        )
        
        if not updated_task:
            return {
                "action": "error",
                "task": None,
                "message": f"❌ Failed to update task"
            }
        
        # Build descriptive message about what changed
        changes = []
        if new_description:
            changes.append(f"description → '{new_description}'")
        if new_type:
            changes.append(f"type → {new_type}")
        if new_deadline:
            changes.append(f"deadline → {format_date(new_deadline)}")
        if new_status:
            changes.append(f"status → {new_status}")
        
        change_summary = ", ".join(changes) if changes else "no changes"
        
        return {
            "action": "update",
            "task": updated_task,
            "message": f"✅ Updated task '{task_to_update.description}': {change_summary}"
        }
    
    def execute_list_tasks(self, tool_call: ListTasks, user_id: str) -> Dict[str, Any]:
        """Execute a list_tasks tool call.
        
        Args:
            tool_call: The ListTasks tool call with period
            user_id: The user's Discord ID
            
        Returns:
            Result dict with action, tasks, period, and formatted message
        """
        period = tool_call.period
        
        if period == "week":
            tasks = self.task_repository.get_incomplete_tasks_this_week(user_id=user_id)
            week_start = get_week_start()
            week_end = get_week_end()
            period_str = f"{format_date(week_start)} to {format_date(week_end)}"
        else:
            # Default to today
            tasks = self.task_repository.get_incomplete_tasks(get_today(), user_id=user_id)
            period_str = format_date(get_today())
            period = "today"
        
        if not tasks:
            message = f"✅ No incomplete tasks for {period} ({period_str})!"
        else:
            header = f"📋 **Tasks for {'Today' if period == 'today' else 'This Week'} ({period_str})**\n\n"
            task_lines = []
            for i, task in enumerate(tasks, 1):
                task_lines.append(
                    f"{i}. **{task.description}**\n"
                    f"   Type: {task.type} | Deadline: {format_date(task.date_deadline)} | Status: {task.status}"
                )
            message = header + "\n\n".join(task_lines)
        
        return {
            "action": "query",
            "tasks": tasks,
            "period": period,
            "message": message
        }
    
    def execute_tool_calls(self, tool_calls: List[Any], user_id: str) -> Dict[str, Any]:
        """Execute multiple tool calls and aggregate results.
        
        Args:
            tool_calls: List of tool call objects from LLM response
            user_id: The user's Discord ID
            
        Returns:
            Aggregated result with messages from all tool executions
        """
        results = []
        all_tasks = []
        
        for tool_call in tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]
            
            if tool_name == "CreateTask":
                create_tool = CreateTask(**tool_args)
                result = self.execute_create_task(create_tool, user_id)
                results.append(result)
                if result.get("task"):
                    all_tasks.append(result["task"])
                    
            elif tool_name == "UpdateTask":
                update_tool = UpdateTask(**tool_args)
                result = self.execute_update_task(update_tool, user_id)
                results.append(result)
                if result.get("task"):
                    all_tasks.append(result["task"])
                    
            elif tool_name == "ListTasks":
                list_tool = ListTasks(**tool_args)
                result = self.execute_list_tasks(list_tool, user_id)
                results.append(result)
                if result.get("tasks"):
                    all_tasks.extend(result["tasks"])
        
        # Aggregate messages
        messages = [r["message"] for r in results if r.get("message")]
        
        # Determine primary action
        actions = [r["action"] for r in results]
        if "create" in actions:
            primary_action = "create"
        elif "update" in actions:
            primary_action = "update"
        elif "query" in actions:
            primary_action = "query"
        else:
            primary_action = "none"
        
        return {
            "action": primary_action,
            "tasks": all_tasks,
            "message": "\n\n".join(messages) if messages else None,
            "results": results,
        }
