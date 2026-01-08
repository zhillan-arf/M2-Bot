"""LLM debug logger for tracking LLM operations during creation/extraction."""
import logging
from pathlib import Path
from typing import List, Dict, Any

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


def log_tool_call(tool_name: str, tool_args: Dict[str, Any], result: Dict[str, Any]) -> None:
    """Log a tool call execution."""
    lines = [
        "",
        f"[Tool Call] {tool_name}",
        "  Arguments:",
    ]
    
    for key, value in tool_args.items():
        # Truncate long values
        value_str = str(value)
        if len(value_str) > 80:
            value_str = value_str[:80] + "..."
        lines.append(f"    {key}: {value_str}")
    
    lines.append("  Result:")
    action = result.get("action", "unknown")
    message = result.get("message", "")
    if len(message) > 100:
        message = message[:100] + "..."
    message = message.replace("\n", " | ")
    
    lines.append(f"    Action: {action}")
    lines.append(f"    Message: {message}")
    
    llm_logger.info("\n".join(lines))
