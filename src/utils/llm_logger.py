"""LLM debug logger for tracking LLM operations during creation/extraction."""
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

# Create logs directory if it doesn't exist
logs_dir = Path(__file__).parent.parent.parent / "logs"
logs_dir.mkdir(exist_ok=True)

# Create dedicated LLM logger
llm_logger = logging.getLogger("llm_debug")
llm_logger.setLevel(logging.DEBUG)

# Prevent propagation to root logger to avoid duplicate logs
llm_logger.propagate = False

# Console handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.DEBUG)
console_format = logging.Formatter("%(message)s")
console_handler.setFormatter(console_format)

# File handler
file_handler = logging.FileHandler(logs_dir / "llm_debug.log", encoding="utf-8")
file_handler.setLevel(logging.DEBUG)
file_format = logging.Formatter("%(asctime)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
file_handler.setFormatter(file_format)

# Add handlers (only if not already added)
if not llm_logger.handlers:
    llm_logger.addHandler(console_handler)
    llm_logger.addHandler(file_handler)


def log_observation_extraction(log_content: str, observations: List[Any]) -> None:
    """Log observation extraction from log content."""
    # Truncate log content for readability
    content_preview = log_content[:150] + "..." if len(log_content) > 150 else log_content
    content_preview = content_preview.replace("\n", " | ")
    
    lines = [
        "",
        "[LLM] Observation Extraction",
        f"  Log content: \"{content_preview}\"",
        "  Extracted observations:",
    ]
    
    if not observations:
        lines.append("    (no observations)")
    else:
        for i, obs in enumerate(observations, 1):
            if hasattr(obs, 'type') and hasattr(obs, 'name'):
                # Observation object
                obs_type = obs.type
                name = obs.name
                desc = getattr(obs, 'description', '')[:60] + "..." if len(getattr(obs, 'description', '')) > 60 else getattr(obs, 'description', '')
            elif isinstance(obs, dict):
                obs_type = obs.get("type", "unknown")
                name = obs.get("name", "unnamed")
                desc = obs.get("description", "")[:60] + "..." if len(obs.get("description", "")) > 60 else obs.get("description", "")
            else:
                obs_type = "unknown"
                name = str(obs)[:30]
                desc = ""
            desc = desc.replace("\n", " ")
            lines.append(f"    {i}. [{obs_type}] {name} - {desc}")
    
    llm_logger.info("\n".join(lines))


def log_task_parsing(message: str, parsed_tasks: List[Dict[str, Any]]) -> None:
    """Log task parsing from user message."""
    # Truncate message for readability
    msg_preview = message[:100] + "..." if len(message) > 100 else message
    msg_preview = msg_preview.replace("\n", " | ")
    
    lines = [
        "",
        "[LLM] Task Parsing",
        f"  Message: \"{msg_preview}\"",
        "  Parsed tasks:",
    ]
    
    if not parsed_tasks:
        lines.append("    (no tasks parsed)")
    else:
        for i, task in enumerate(parsed_tasks, 1):
            action = task.get("action", "unknown")
            description = task.get("description", "")[:50]
            status = task.get("status", "")
            task_type = task.get("type", "")
            
            task_info = f"[{action}] {description}"
            if status:
                task_info += f" (status: {status})"
            if task_type:
                task_info += f" (type: {task_type})"
            
            lines.append(f"    {i}. {task_info}")
    
    llm_logger.info("\n".join(lines))


def log_intent_classification(message: str, intent_result: Dict[str, Any]) -> None:
    """Log intent classification result."""
    msg_preview = message[:100] + "..." if len(message) > 100 else message
    msg_preview = msg_preview.replace("\n", " | ")
    
    intent = intent_result.get("intent", "unknown")
    period = intent_result.get("period")
    
    lines = [
        "",
        "[LLM] Intent Classification",
        f"  Message: \"{msg_preview}\"",
        f"  Intent: {intent}",
    ]
    
    if period:
        lines.append(f"  Period: {period}")
    
    llm_logger.info("\n".join(lines))


def log_duplicate_check(task1: str, task2: str, result: Dict[str, Any]) -> None:
    """Log duplicate check between two tasks."""
    task1_preview = task1[:50] + "..." if len(task1) > 50 else task1
    task2_preview = task2[:50] + "..." if len(task2) > 50 else task2
    
    relationship = result.get("relationship", "unknown")
    merge_suggestion = result.get("merge_suggestion")
    reason = result.get("reason")
    
    lines = [
        "",
        "[LLM] Duplicate Check",
        f"  Task 1: \"{task1_preview}\"",
        f"  Task 2: \"{task2_preview}\"",
        f"  Relationship: {relationship}",
    ]
    
    if merge_suggestion:
        lines.append(f"  Merge suggestion: {merge_suggestion}")
    if reason:
        lines.append(f"  Reason: {reason}")
    
    llm_logger.info("\n".join(lines))

