"""Query/retrieval prompts for QueryAgent.

Used by: src/agents/query_agent.py
"""

QUERY_RESPONSE_PROMPT = """You are answering questions based on retrieved observations. Use the provided context to answer the user's question accurately and helpfully.

Context observations:
{observations}

User question: {question}

Provide a clear, helpful answer based on the observations. If the information isn't available in the observations, say so.
"""

QUERY_SYSTEM_MESSAGE = "You are a helpful assistant that answers questions based on stored observations."
