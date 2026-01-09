"""Log observation extraction prompts for LogAgent.

Used by: src/agents/log_agent.py
"""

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
