"""Data models for database entities."""
from datetime import datetime, date
from typing import Literal, Optional
from pydantic import BaseModel, Field


class Task(BaseModel):
    """Task model."""
    id: str
    date_created: datetime
    date_deadline: date
    description: str
    type: Literal["personal", "company"]
    status: Literal["wip", "completed", "dropped"]
    user_id: Optional[str] = None


class Log(BaseModel):
    """Log model."""
    id: str
    date: date
    content: str


class Observation(BaseModel):
    """Observation model."""
    id: str
    date_created: date
    type: Literal["person", "place", "concept"]
    name: str
    description: str


class Transaction(BaseModel):
    """Transaction model."""
    id: str
    date_created: date
    description: str
    type: Literal["income", "expenditure"]
    amount: int  # in rupiah

