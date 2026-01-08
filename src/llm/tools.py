"""Tool definitions for LLM tool calling."""
from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class CreateTask(BaseModel):
    """Create a new task."""
    description: str = Field(description="Clear, complete description of the task")
    task_type: Literal["personal", "company"] = Field(
        default="personal",
        description="Type of task - personal or company related"
    )
    deadline: str = Field(
        description="Deadline date in YYYY-MM-DD format. Use today's date if not specified."
    )


class UpdateTask(BaseModel):
    """Update an existing task. Only specified fields will be modified."""
    search_description: str = Field(
        description="Description to match the existing task (used for semantic lookup)"
    )
    new_description: Optional[str] = Field(
        default=None,
        description="New description if changing the task description"
    )
    new_type: Optional[Literal["personal", "company"]] = Field(
        default=None,
        description="New type if changing (personal or company)"
    )
    new_deadline: Optional[str] = Field(
        default=None,
        description="New deadline in YYYY-MM-DD format if changing"
    )
    new_status: Optional[Literal["wip", "completed", "dropped"]] = Field(
        default=None,
        description="New status if changing (wip, completed, or dropped)"
    )


class ListTasks(BaseModel):
    """Query and list tasks for a time period."""
    period: Literal["today", "week", "all"] = Field(
        default="today",
        description="Time period to query tasks for"
    )


class QueryObservation(BaseModel):
    """Answer questions about stored observations (people, places, concepts)."""
    question: str = Field(
        description="The question to answer about people, places, or concepts"
    )


class ParseTransactions(BaseModel):
    """Parse financial transactions from text."""
    transactions_text: str = Field(
        description="Raw text containing transaction entries to parse"
    )


class Transaction(BaseModel):
    """A single parsed transaction."""
    description: str = Field(description="Transaction description")
    transaction_type: Literal["income", "expenditure"] = Field(
        description="Whether this is income or expenditure"
    )
    amount: int = Field(description="Amount in rupiah (integer)")


class SearchNews(BaseModel):
    """Search for news articles with multi-faceted filtering.

    Use this when the user asks about news, current events, or what's happening.
    Supports multiple topics, entity filtering, statement extraction, and language filtering.
    The user must specify at least one topic - reject if no topic given.
    """
    topics: List[str] = Field(
        description="List of topics to search for. Extract ALL relevant aspects from the query (e.g., ['RAPBN 2026', 'masalah anggaran', 'keterlambatan']). Each topic should be specific enough to search."
    )
    entities: Optional[List[str]] = Field(
        default=None,
        description="Person, organization, or location names to filter by (e.g., ['Purbaya', 'DPR', 'Tangerang Selatan', 'Jakarta']). Use when user asks about specific people, organizations, cities, regions, or places."
    )
    time_scope: Literal["today", "week", "custom"] = Field(
        default="today",
        description="Time range: 'today' for today's news, 'week' for last 7 days, 'custom' to use days_back parameter."
    )
    days_back: Optional[int] = Field(
        default=None,
        description="Custom number of days to search back (1-30). Only used when time_scope='custom'."
    )
    language: Literal["id", "en", "all"] = Field(
        default="id",
        description="Language filter: 'id' for Indonesian (default), 'en' for English, 'all' for both."
    )
    extract_statements: bool = Field(
        default=False,
        description="Set to True when user asks for quotes, statements, comments, or 'what did X say about Y'."
    )
    original_query: str = Field(
        description="The user's original question verbatim - this helps provide better summarization."
    )


# List of all tools for binding to LLM
TASK_TOOLS = [CreateTask, UpdateTask, ListTasks]
QUERY_TOOLS = [QueryObservation]
NEWS_TOOLS = [SearchNews]
BALANCE_TOOLS = [ParseTransactions]
ALL_CHAT_TOOLS = TASK_TOOLS + QUERY_TOOLS + NEWS_TOOLS

