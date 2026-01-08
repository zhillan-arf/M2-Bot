"""Utilities for processing LLM responses."""
import re


def strip_thinking_tokens(response: str) -> str:
    """Remove DeepSeek-R1 reasoning/thinking tokens from response.
    
    DeepSeek-R1 models output chain-of-thought reasoning wrapped in <think>...</think>
    tags. This function strips those tokens so users only see the final response.
    
    Args:
        response: The raw LLM response that may contain <think> tokens
        
    Returns:
        Cleaned response with thinking tokens removed
    """
    if not response:
        return response
    
    # Remove <think>...</think> blocks (including multiline content)
    cleaned = re.sub(r'<think>.*?</think>', '', response, flags=re.DOTALL)
    
    # Clean up any extra whitespace left behind
    cleaned = cleaned.strip()
    
    # Normalize multiple newlines to max 2
    cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
    
    return cleaned

