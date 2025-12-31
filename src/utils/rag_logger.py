"""RAG debug logger for tracking retrieved contexts and similarity scores."""
import logging
import os
from pathlib import Path
from typing import List, Dict, Any

# Create logs directory if it doesn't exist
logs_dir = Path(__file__).parent.parent.parent / "logs"
logs_dir.mkdir(exist_ok=True)

# Create dedicated RAG logger
rag_logger = logging.getLogger("rag_debug")
rag_logger.setLevel(logging.DEBUG)

# Prevent propagation to root logger to avoid duplicate logs
rag_logger.propagate = False

# Console handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.DEBUG)
console_format = logging.Formatter("%(message)s")
console_handler.setFormatter(console_format)

# File handler
file_handler = logging.FileHandler(logs_dir / "rag_debug.log", encoding="utf-8")
file_handler.setLevel(logging.DEBUG)
file_format = logging.Formatter("%(asctime)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
file_handler.setFormatter(file_format)

# Add handlers (only if not already added)
if not rag_logger.handlers:
    rag_logger.addHandler(console_handler)
    rag_logger.addHandler(file_handler)


def log_observation_search(query: str, results: List[Dict[str, Any]]) -> None:
    """Log observation search query and results with scores."""
    lines = [
        "",
        "[RAG] Observation Search",
        f"  Query: \"{query}\"",
        "  Results:",
    ]
    
    if not results:
        lines.append("    (no results)")
    else:
        for i, obs in enumerate(results, 1):
            score = obs.get("score", 0)
            obs_type = obs.get("type", "unknown")
            name = obs.get("name", "unnamed")
            description = obs.get("description", "")
            # Truncate description for readability
            desc_preview = description[:80] + "..." if len(description) > 80 else description
            desc_preview = desc_preview.replace("\n", " ")
            lines.append(f"    {i}. [{score:.2f}] {obs_type}: {name} - {desc_preview}")
    
    rag_logger.info("\n".join(lines))


def log_task_search(query: str, results: List[Dict[str, Any]]) -> None:
    """Log task similarity search query and results with scores."""
    lines = [
        "",
        "[RAG] Task Search",
        f"  Query: \"{query}\"",
        "  Results:",
    ]
    
    if not results:
        lines.append("    (no results)")
    else:
        for i, result in enumerate(results, 1):
            score = result.get("score", 0)
            task = result.get("task")
            if task:
                description = task.description[:60] + "..." if len(task.description) > 60 else task.description
                status = task.status
                lines.append(f"    {i}. [{score:.2f}] {description} - status: {status}")
            else:
                lines.append(f"    {i}. [{score:.2f}] (task data unavailable)")
    
    rag_logger.info("\n".join(lines))

