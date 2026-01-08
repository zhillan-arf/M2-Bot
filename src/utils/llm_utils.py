"""Utility functions for LLM interactions."""
import json
import re
from typing import Dict, Any, Optional, Union, List


def extract_json_from_response(content: str) -> Optional[Union[Dict[str, Any], List[Any]]]:
    """
    Extract JSON from LLM response, handling markdown code blocks.
    
    Args:
        content: The raw LLM response content
        
    Returns:
        Parsed JSON as dict or list, or None if parsing fails
    """
    if not content or not isinstance(content, str):
        return None
    
    try:
        # Try to extract JSON from markdown code blocks
        if "```json" in content:
            json_start = content.find("```json") + 7
            json_end = content.find("```", json_start)
            if json_end != -1:
                content = content[json_start:json_end].strip()
        elif "```" in content:
            json_start = content.find("```") + 3
            json_end = content.find("```", json_start)
            if json_end != -1:
                content = content[json_start:json_end].strip()
        
        # Try to parse as JSON
        parsed = json.loads(content)
        # Ensure we return only dict or list, not strings or other types
        if isinstance(parsed, (dict, list)):
            return parsed
        return None
    except json.JSONDecodeError:
        pass
    except (TypeError, ValueError):
        return None
    
    # Fallback: try to extract JSON object using regex
    try:
        json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', content, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group())
            if isinstance(parsed, (dict, list)):
                return parsed
    except (json.JSONDecodeError, TypeError, ValueError):
        pass
    
    # Try to extract JSON array
    try:
        json_match = re.search(r'\[[^\]]*(?:\[[^\]]*\][^\]]*)*\]', content, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group())
            if isinstance(parsed, (dict, list)):
                return parsed
    except (json.JSONDecodeError, TypeError, ValueError):
        pass
    
    return None

