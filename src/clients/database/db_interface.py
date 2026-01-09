"""Database interface protocol for abstracting database providers."""
from typing import Any, Dict, List, Optional, Protocol, Self


class QueryBuilder(Protocol):
    """Protocol for building database queries with chainable methods."""
    
    def eq(self, column: str, value: Any) -> Self:
        """Filter by equality."""
        ...
    
    def neq(self, column: str, value: Any) -> Self:
        """Filter by inequality."""
        ...
    
    def gt(self, column: str, value: Any) -> Self:
        """Filter by greater than."""
        ...
    
    def gte(self, column: str, value: Any) -> Self:
        """Filter by greater than or equal."""
        ...
    
    def lt(self, column: str, value: Any) -> Self:
        """Filter by less than."""
        ...
    
    def lte(self, column: str, value: Any) -> Self:
        """Filter by less than or equal."""
        ...
    
    def in_(self, column: str, values: List[Any]) -> Self:
        """Filter by value in list."""
        ...
    
    def execute(self) -> "QueryResult":
        """Execute the query and return results."""
        ...


class QueryResult:
    """Result of a database query."""
    
    def __init__(self, data: List[Dict[str, Any]]):
        self.data = data


class DatabaseClient(Protocol):
    """Protocol for database client implementations.
    
    This defines the interface that both Supabase and PostgreSQL clients must implement.
    The interface is designed to match Supabase's query builder pattern for minimal
    changes to existing service code.
    """
    
    def table(self, name: str) -> "TableClient":
        """Get a table client for the specified table."""
        ...


class TableClient(Protocol):
    """Protocol for table-level operations."""
    
    def insert(self, data: Dict[str, Any]) -> "InsertBuilder":
        """Insert a new row."""
        ...
    
    def select(self, columns: str = "*") -> "SelectBuilder":
        """Select rows from the table."""
        ...
    
    def update(self, data: Dict[str, Any]) -> "UpdateBuilder":
        """Update rows in the table."""
        ...
    
    def delete(self) -> "DeleteBuilder":
        """Delete rows from the table."""
        ...


class InsertBuilder(Protocol):
    """Protocol for insert operations."""
    
    def execute(self) -> QueryResult:
        """Execute the insert."""
        ...


class SelectBuilder(QueryBuilder, Protocol):
    """Protocol for select operations with filtering."""
    pass


class UpdateBuilder(QueryBuilder, Protocol):
    """Protocol for update operations with filtering."""
    pass


class DeleteBuilder(QueryBuilder, Protocol):
    """Protocol for delete operations with filtering."""
    pass

