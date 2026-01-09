"""Query orchestrator for information retrieval."""
from typing import List, Dict, Any
from langchain_core.messages import HumanMessage, SystemMessage
from src.clients.llm.llm_factory import get_llm
from src.prompts.query import QUERY_RESPONSE_PROMPT, QUERY_SYSTEM_MESSAGE
from src.repositories.log_repository import LogRepository


class QueryOrchestrator:
    """Orchestrator for answering questions using observation retrieval."""
    
    def __init__(self):
        self.llm = get_llm()
        self.log_repository = LogRepository()
    
    async def answer_query(self, query: str) -> str:
        """Answer a query using semantic search over observations."""
        # Search for relevant observations
        observations = self.log_repository.search_observations(query, limit=5)
        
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
            SystemMessage(content=QUERY_SYSTEM_MESSAGE),
            HumanMessage(content=prompt),
        ]
        
        response = await self.llm.ainvoke(messages)
        return response.content
    
    def find_relevant_observations(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Find observations relevant to a query."""
        return self.log_repository.search_observations(query, limit=limit)

