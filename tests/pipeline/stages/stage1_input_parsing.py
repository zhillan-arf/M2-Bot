"""Input parsing stage testing.

Stage 1: Parse user query into SearchNews tool call parameters.

This stage:
- Takes a user message as input
- Uses LLM to extract SearchNews tool call
- Validates that the extracted parameters are sensible
- Tests various query patterns (simple, complex, entity-specific, etc.)
"""

import json
from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage

from src.clients.llm.llm_factory import get_llm
from src.clients.llm.tools import SearchNews
from tests.pipeline.base import PipelineStage
from tests.pipeline.registry import register_stage


# System prompt for news query extraction
NEWS_EXTRACTION_SYSTEM_PROMPT = """You are a helpful assistant that extracts news search parameters from user queries.

When a user asks about news or current events, extract the appropriate SearchNews parameters.

Guidelines:
- topics: Extract ALL relevant search topics from the query. Be specific but comprehensive.
- entities: Extract person names, organization names, or location names if mentioned.
- time_scope: Use "today" for today's news, "week" for recent news, "custom" for specific time ranges.
- language: Default to "id" (Indonesian) unless user asks for English news.
- extract_statements: Set true when user asks for quotes or "what did X say".
- original_query: Copy the user's question verbatim.

Always respond with a SearchNews tool call."""


@register_stage
class InputParsingStage(PipelineStage):
    """Test stage for input parsing (LLM tool calling).

    Input format:
        user_message: str - The user's message/query

    Output format:
        tool_call: Dict - The extracted tool call parameters
        topics: List[str] - Extracted topics
        entities: Optional[List[str]] - Extracted entities
        time_scope: str - Extracted time scope
        language: str - Extracted language
        extract_statements: bool - Whether to extract statements
        original_query: str - The original query passed through
        raw_response: str - Raw LLM response for debugging
    """

    stage_name = "input_parsing"
    stage_number = 1
    service_name = "news"

    def __init__(self, settings: Optional[Dict[str, Any]] = None):
        super().__init__(settings)
        self._llm = None

    @property
    def llm(self):
        """Lazy-load LLM with tool binding."""
        if self._llm is None:
            base_llm = get_llm()
            self._llm = base_llm.bind_tools([SearchNews])
        return self._llm

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Parse user message into SearchNews parameters."""
        user_message = input_data.get("user_message", "")

        messages = [
            SystemMessage(content=NEWS_EXTRACTION_SYSTEM_PROMPT),
            HumanMessage(content=user_message),
        ]

        # Invoke LLM synchronously
        import asyncio

        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        response = loop.run_until_complete(self.llm.ainvoke(messages))

        output = {
            "raw_response": str(response.content) if response.content else "",
            "tool_calls_count": len(response.tool_calls) if response.tool_calls else 0,
        }

        # Extract tool call if present
        if response.tool_calls:
            tool_call = response.tool_calls[0]
            args = tool_call.get("args", {})

            output["tool_call"] = {
                "name": tool_call.get("name", ""),
                "args": args,
            }
            output["topics"] = args.get("topics", [])
            output["entities"] = args.get("entities")
            output["time_scope"] = args.get("time_scope", "today")
            output["days_back"] = args.get("days_back")
            output["language"] = args.get("language", "id")
            output["extract_statements"] = args.get("extract_statements", False)
            output["original_query"] = args.get("original_query", "")
        else:
            output["error"] = "No tool call extracted"

        return output

    def validate(
        self,
        output: Dict[str, Any],
        expected: Dict[str, Any],
    ) -> Dict[str, Dict[str, Any]]:
        """Validate extracted parameters against expected values."""
        assertions = {}

        # Check tool was called
        if "tool_called" in expected:
            assertions["tool_called"] = {
                "expected": expected["tool_called"],
                "actual": output.get("tool_calls_count", 0) > 0,
                "pass": (output.get("tool_calls_count", 0) > 0) == expected["tool_called"],
            }

        # Check topics extracted
        if "has_topics" in expected:
            has_topics = len(output.get("topics", [])) > 0
            assertions["has_topics"] = {
                "expected": expected["has_topics"],
                "actual": has_topics,
                "pass": has_topics == expected["has_topics"],
            }

        # Check specific topic is present
        if "topic_contains" in expected:
            topics = output.get("topics", [])
            topics_lower = [t.lower() for t in topics]
            expected_topic = expected["topic_contains"].lower()
            contains = any(expected_topic in t for t in topics_lower)
            assertions["topic_contains"] = {
                "expected": f"contains '{expected['topic_contains']}'",
                "actual": topics,
                "pass": contains,
            }

        # Check minimum number of topics
        if "min_topics" in expected:
            topic_count = len(output.get("topics", []))
            assertions["min_topics"] = {
                "expected": f">= {expected['min_topics']}",
                "actual": topic_count,
                "pass": topic_count >= expected["min_topics"],
            }

        # Check entities extracted
        if "has_entities" in expected:
            has_entities = output.get("entities") is not None and len(output.get("entities", [])) > 0
            assertions["has_entities"] = {
                "expected": expected["has_entities"],
                "actual": has_entities,
                "pass": has_entities == expected["has_entities"],
            }

        # Check specific entity is present
        if "entity_contains" in expected:
            entities = output.get("entities") or []
            entities_lower = [e.lower() for e in entities]
            expected_entity = expected["entity_contains"].lower()
            contains = any(expected_entity in e for e in entities_lower)
            assertions["entity_contains"] = {
                "expected": f"contains '{expected['entity_contains']}'",
                "actual": entities,
                "pass": contains,
            }

        # Check time scope
        if "time_scope" in expected:
            assertions["time_scope"] = {
                "expected": expected["time_scope"],
                "actual": output.get("time_scope"),
                "pass": output.get("time_scope") == expected["time_scope"],
            }

        # Check language
        if "language" in expected:
            assertions["language"] = {
                "expected": expected["language"],
                "actual": output.get("language"),
                "pass": output.get("language") == expected["language"],
            }

        # Check extract_statements
        if "extract_statements" in expected:
            assertions["extract_statements"] = {
                "expected": expected["extract_statements"],
                "actual": output.get("extract_statements"),
                "pass": output.get("extract_statements") == expected["extract_statements"],
            }

        # Check original_query is passed through
        if "original_query_contains" in expected:
            original = output.get("original_query", "").lower()
            expected_contains = expected["original_query_contains"].lower()
            assertions["original_query_contains"] = {
                "expected": f"contains '{expected['original_query_contains']}'",
                "actual": output.get("original_query"),
                "pass": expected_contains in original,
            }

        return assertions
