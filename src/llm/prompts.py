"""System prompts and templates for LLM interactions."""

TASK_PARSING_SYSTEM_PROMPT = """You are a task parsing assistant. Your job is to extract task information from user messages.

When a user mentions a task, extract:
- description: A clear description of the task
- type: Either "personal" or "company"
- date_deadline: The deadline date in YYYY-MM-DD format. If no deadline is mentioned, use today's date.
- status: "wip" (work in progress) by default

If the user is indicating they completed or dropped a task, identify which task they're referring to and update its status accordingly.

Respond in JSON format with the following structure:
{
    "action": "create" | "update" | "none",
    "task_id": "id if updating",
    "description": "task description",
    "type": "personal" | "company",
    "date_deadline": "YYYY-MM-DD",
    "status": "wip" | "completed" | "dropped"
}
"""

TASK_DUPLICATE_CHECK_PROMPT = """You are comparing two tasks to determine if they are duplicates or overlapping.

Task 1: {task1_description}
Task 2: {task2_description}

Determine if:
1. They are exact duplicates (same task)
2. They are overlapping (related but not identical - might need merging)
3. They are different tasks

Respond in JSON format:
{
    "relationship": "duplicate" | "overlapping" | "different",
    "merge_suggestion": "suggested merged description if overlapping",
    "reason": "explanation"
}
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

TRANSACTION_PARSING_PROMPT = """You are parsing financial transactions from text. Transactions are in Indonesian Rupiah.

Examples:
- "Nescafe Coffee -5.5k" → expenditure, 5500
- "Salary +5000k" → income, 5000000
- "Lunch -25.000" → expenditure, 25000

Parse each transaction line and return JSON array:
[
    {
        "description": "transaction description",
        "type": "income" | "expenditure",
        "amount": 5500
    },
    ...
]

Amounts should be integers in rupiah. Handle "k" (thousands) and other common abbreviations.
"""

QUERY_RESPONSE_PROMPT = """You are answering questions based on retrieved observations. Use the provided context to answer the user's question accurately and helpfully.

Context observations:
{observations}

User question: {question}

Provide a clear, helpful answer based on the observations. If the information isn't available in the observations, say so.
"""

INTENT_CLASSIFICATION_PROMPT = """You are an intent classification assistant. Your job is to classify user messages in a task management context.

Classify the user's intent into one of these categories:
- "task_query": User is asking to see/list their tasks (e.g., "what are my tasks?", "show me tasks for today", "are there any tasks today?", "what do I need to do?")
- "observation_query": User is asking about a person, place, or concept (e.g., "who is John?", "what is Project X?", "tell me about the office")
- "task_create": User wants to create a new task
- "task_update": User wants to update an existing task status
- "other": None of the above

For task queries, also determine the time period:
- "today": User is asking about today's tasks
- "week": User is asking about this week's tasks
- "all": User is asking about all tasks (no time restriction)

Respond in JSON format:
{{
    "intent": "task_query" | "observation_query" | "task_create" | "task_update" | "other",
    "period": "today" | "week" | "all" | null
}}

The period field should only be set when intent is "task_query", otherwise it should be null.
"""

