"""Tool definitions for LLM tool calling."""
from typing import Literal, Optional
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


# List of all tools for binding to LLM
TASK_TOOLS = [CreateTask, UpdateTask, ListTasks]
QUERY_TOOLS = [QueryObservation]
BALANCE_TOOLS = [ParseTransactions]
ALL_CHAT_TOOLS = TASK_TOOLS + QUERY_TOOLS

