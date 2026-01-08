"""System prompts and templates for LLM interactions."""

# Legacy prompt - kept for reference but no longer used (replaced by tool calling)
# TASK_PARSING_SYSTEM_PROMPT = """..."""

# Legacy prompt - removed (duplicate checking now uses vector similarity only)
# TASK_DUPLICATE_CHECK_PROMPT = """..."""

# Legacy prompt - removed (intent classification now handled via tool calling)
# INTENT_CLASSIFICATION_PROMPT = """..."""

LOG_OBSERVATION_EXTRACTION_PROMPT = """You are extracting observations from a daily log. Observations can be:
- person: People mentioned, their roles, agendas, skills, background info
- place: Locations mentioned, amenities, location details
- concept: Companies, technologies, or projects mentioned

Extract all observations and return them as a JSON array:
[
    {
        "type": "person" | "place" | "concept",
        "name": "name of the person/place/concept",
        "description": "detailed description including all relevant information"
    },
    ...
]

Be thorough and extract all relevant information about each observation.
"""

QUERY_RESPONSE_PROMPT = """You are answering questions based on retrieved observations. Use the provided context to answer the user's question accurately and helpfully.

Context observations:
{observations}

User question: {question}

Provide a clear, helpful answer based on the observations. If the information isn't available in the observations, say so.
"""
