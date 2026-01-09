"""LLM prompts organized by service domain.

This module centralizes all long-form LLM prompts used across the application.
Prompts are organized by the service/agent that uses them.

Usage:
    from src.prompts import CHAT_SYSTEM_PROMPT
    from src.prompts.news import NEWS_SUMMARIZATION_PROMPT
"""

from src.prompts.chat import CHAT_SYSTEM_PROMPT
from src.prompts.news import NEWS_SUMMARIZATION_PROMPT, NEWS_SYSTEM_MESSAGE
from src.prompts.log import LOG_OBSERVATION_EXTRACTION_PROMPT
from src.prompts.query import QUERY_RESPONSE_PROMPT, QUERY_SYSTEM_MESSAGE
from src.prompts.balance import TRANSACTION_SYSTEM_PROMPT

__all__ = [
    "CHAT_SYSTEM_PROMPT",
    "NEWS_SUMMARIZATION_PROMPT",
    "NEWS_SYSTEM_MESSAGE",
    "LOG_OBSERVATION_EXTRACTION_PROMPT",
    "QUERY_RESPONSE_PROMPT",
    "QUERY_SYSTEM_MESSAGE",
    "TRANSACTION_SYSTEM_PROMPT",
]
