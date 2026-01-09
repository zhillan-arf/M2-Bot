"""Log parsing and observation extraction orchestrator."""
from typing import List, Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from src.clients.llm.llm_factory import get_llm
from src.prompts.log import LOG_OBSERVATION_EXTRACTION_PROMPT
from src.repositories.log_repository import LogRepository
from src.utils.llm_utils import extract_json_from_response
from src.utils.pipeline_logger import span
from config.settings import settings
from datetime import date


class LogOrchestrator:
    """Orchestrator for parsing logs and extracting observations."""

    def __init__(self):
        self.llm = get_llm()
        self.log_repository = LogRepository()

    async def extract_observations(self, log_content: str, log_date: date) -> List[Dict[str, Any]]:
        """Extract observations from log content."""
        with span("log.observation_extraction", "log") as extraction_span:
            prompt = LOG_OBSERVATION_EXTRACTION_PROMPT
            messages = [
                SystemMessage(content=prompt),
                HumanMessage(content=f"Log content:\n{log_content}"),
            ]

            response = await self.llm.ainvoke(messages)
            content = response.content

            # Parse JSON response using utility function
            observations_data = extract_json_from_response(content)

            created_observations = []
            if observations_data and isinstance(observations_data, list):
                # Create or update observations
                for obs_data in observations_data:
                    if isinstance(obs_data, dict) and "type" in obs_data and "name" in obs_data:
                        obs = self.log_repository.create_or_update_observation(
                            obs_type=obs_data["type"],
                            name=obs_data["name"],
                            description=obs_data.get("description", ""),
                            obs_date=log_date,
                        )
                        created_observations.append(obs)

            # Log extraction results
            obs_types = {}
            for obs in created_observations:
                obs_type = getattr(obs, 'type', 'unknown') if hasattr(obs, 'type') else obs.get('type', 'unknown')
                obs_types[obs_type] = obs_types.get(obs_type, 0) + 1

            extraction_span.set_attributes({
                "llm_provider": settings.LLM_PROVIDER,
                "llm_model": settings.LLM_MODEL,
                "prompt_name": "LOG_OBSERVATION_EXTRACTION_PROMPT",
                "log_content_length": len(log_content),
                "observations_extracted": len(created_observations),
                "observation_types": obs_types,
            })

            return created_observations

