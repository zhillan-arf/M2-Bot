"""Log parsing and observation extraction agent."""
from typing import List, Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from src.llm.llm_factory import get_llm
from src.llm.prompts import LOG_OBSERVATION_EXTRACTION_PROMPT
from src.services.log_service import LogService
from src.utils.date_utils import format_date
from src.utils.llm_utils import extract_json_from_response
from src.utils.llm_logger import log_observation_extraction
from datetime import date


class LogAgent:
    """Agent for parsing logs and extracting observations."""
    
    def __init__(self):
        self.llm = get_llm()
        self.log_service = LogService()
    
    async def extract_observations(self, log_content: str, log_date: date) -> List[Dict[str, Any]]:
        """Extract observations from log content."""
        prompt = LOG_OBSERVATION_EXTRACTION_PROMPT
        messages = [
            SystemMessage(content=prompt),
            HumanMessage(content=f"Log content:\n{log_content}"),
        ]
        
        response = await self.llm.ainvoke(messages)
        content = response.content
        
        # Parse JSON response using utility function
        observations_data = extract_json_from_response(content)
        
        if observations_data and isinstance(observations_data, list):
            # Create or update observations
            created_observations = []
            for obs_data in observations_data:
                if isinstance(obs_data, dict) and "type" in obs_data and "name" in obs_data:
                    obs = self.log_service.create_or_update_observation(
                        obs_type=obs_data["type"],
                        name=obs_data["name"],
                        description=obs_data.get("description", ""),
                        obs_date=log_date,
                    )
                    created_observations.append(obs)
            
            # Log the extraction results
            log_observation_extraction(log_content, created_observations)
            return created_observations
        
        # Log even when no observations extracted
        log_observation_extraction(log_content, [])
        return []

