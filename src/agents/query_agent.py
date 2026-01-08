"""Query agent for information retrieval."""
from typing import List, Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from src.llm.llm_factory import get_llm
from src.llm.prompts import QUERY_RESPONSE_PROMPT
from src.services.log_service import LogService


class QueryAgent:
    """Agent for answering questions using observation retrieval."""
    
    def __init__(self):
        self.llm = get_llm()
        self.log_service = LogService()
    
    async def answer_query(self, query: str) -> str:
        """Answer a query using semantic search over observations."""
        # Search for relevant observations
        observations = self.log_service.search_observations(query, limit=5)
        
        if not observations:
            return "I don't have any information about that in my records."
        
        # Format observations for context
        context = "\n\n".join([
            f"- {obs['name']} ({obs['type']}): {obs['description']}"
            for obs in observations
        ])
        
        # Escape curly braces in user input to prevent format() errors
        escaped_context = context.replace("{", "{{").replace("}", "}}")
        escaped_query = query.replace("{", "{{").replace("}", "}}")
        
        # Generate response using LLM
        prompt = QUERY_RESPONSE_PROMPT.format(
            observations=escaped_context,
            question=escaped_query,
        )
        
        messages = [
            SystemMessage(content="You are a helpful assistant that answers questions based on stored observations."),
            HumanMessage(content=prompt),
        ]
        
        response = await self.llm.ainvoke(messages)
        return response.content
    
    def find_relevant_observations(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Find observations relevant to a query."""
        return self.log_service.search_observations(query, limit=limit)

