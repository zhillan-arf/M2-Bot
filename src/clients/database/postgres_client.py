"""PostgreSQL client implementation matching the database interface."""
import psycopg2
from psycopg2.extras import RealDictCursor
from typing import Any, Dict, List, Optional, Self
from contextlib import contextmanager

from config.settings import settings
from src.clients.database.db_interface import QueryResult


class PostgresConnection:
    """Manages PostgreSQL connection pooling."""
    
    _instance: Optional["PostgresConnection"] = None
    
    def __init__(self):
        self.connection_params = {
            "host": settings.POSTGRES_HOST,
            "port": settings.POSTGRES_PORT,
            "user": settings.POSTGRES_USER,
            "password": settings.POSTGRES_PASSWORD,
            "database": settings.POSTGRES_DATABASE,
        }
    
    @classmethod
    def get_instance(cls) -> "PostgresConnection":
        """Get singleton instance."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    @contextmanager
    def get_cursor(self):
        """Get a database cursor with automatic connection management."""
        conn = psycopg2.connect(**self.connection_params)
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                yield cursor
                conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


class PostgresQueryBuilder:
    """Query builder for PostgreSQL that mimics Supabase's interface."""
    
    def __init__(self, table: str, operation: str, connection: PostgresConnection):
        self.table = table
        self.operation = operation
        self.connection = connection
        self.conditions: List[tuple] = []
        self.columns = "*"
        self.data: Dict[str, Any] = {}
        self.values: List[Any] = []
    
    def _add_condition(self, column: str, operator: str, value: Any) -> Self:
        """Add a condition to the query."""
        self.conditions.append((column, operator, value))
        return self
    
    def eq(self, column: str, value: Any) -> Self:
        """Filter by equality."""
        return self._add_condition(column, "=", value)
    
    def neq(self, column: str, value: Any) -> Self:
        """Filter by inequality."""
        return self._add_condition(column, "!=", value)
    
    def gt(self, column: str, value: Any) -> Self:
        """Filter by greater than."""
        return self._add_condition(column, ">", value)
    
    def gte(self, column: str, value: Any) -> Self:
        """Filter by greater than or equal."""
        return self._add_condition(column, ">=", value)
    
    def lt(self, column: str, value: Any) -> Self:
        """Filter by less than."""
        return self._add_condition(column, "<", value)
    
    def lte(self, column: str, value: Any) -> Self:
        """Filter by less than or equal."""
        return self._add_condition(column, "<=", value)
    
    def in_(self, column: str, values: List[Any]) -> Self:
        """Filter by value in list."""
        self.conditions.append((column, "IN", tuple(values)))
        return self
    
    def _build_where_clause(self) -> tuple[str, List[Any]]:
        """Build WHERE clause from conditions."""
        if not self.conditions:
            return "", []
        
        clauses = []
        params = []
        for column, operator, value in self.conditions:
            if operator == "IN":
                placeholders = ", ".join(["%s"] * len(value))
                clauses.append(f"{column} IN ({placeholders})")
                params.extend(value)
            else:
                clauses.append(f"{column} {operator} %s")
                params.append(value)
        
        return " WHERE " + " AND ".join(clauses), params
    
    def execute(self) -> QueryResult:
        """Execute the query and return results."""
        with self.connection.get_cursor() as cursor:
            if self.operation == "SELECT":
                where_clause, params = self._build_where_clause()
                query = f"SELECT {self.columns} FROM {self.table}{where_clause}"
                cursor.execute(query, params)
                rows = cursor.fetchall()
                return QueryResult([dict(row) for row in rows])
            
            elif self.operation == "INSERT":
                columns = ", ".join(self.data.keys())
                placeholders = ", ".join(["%s"] * len(self.data))
                query = f"INSERT INTO {self.table} ({columns}) VALUES ({placeholders}) RETURNING *"
                cursor.execute(query, list(self.data.values()))
                row = cursor.fetchone()
                return QueryResult([dict(row)] if row else [])
            
            elif self.operation == "UPDATE":
                set_clause = ", ".join([f"{k} = %s" for k in self.data.keys()])
                where_clause, where_params = self._build_where_clause()
                query = f"UPDATE {self.table} SET {set_clause}{where_clause} RETURNING *"
                params = list(self.data.values()) + where_params
                cursor.execute(query, params)
                rows = cursor.fetchall()
                return QueryResult([dict(row) for row in rows])
            
            elif self.operation == "DELETE":
                where_clause, params = self._build_where_clause()
                query = f"DELETE FROM {self.table}{where_clause} RETURNING *"
                cursor.execute(query, params)
                rows = cursor.fetchall()
                return QueryResult([dict(row) for row in rows])
            
            else:
                raise ValueError(f"Unknown operation: {self.operation}")


class PostgresTableClient:
    """Table-level operations for PostgreSQL."""
    
    def __init__(self, table_name: str, connection: PostgresConnection):
        self.table_name = table_name
        self.connection = connection
    
    def insert(self, data: Dict[str, Any]) -> PostgresQueryBuilder:
        """Insert a new row."""
        builder = PostgresQueryBuilder(self.table_name, "INSERT", self.connection)
        builder.data = data
        return builder
    
    def select(self, columns: str = "*") -> PostgresQueryBuilder:
        """Select rows from the table."""
        builder = PostgresQueryBuilder(self.table_name, "SELECT", self.connection)
        builder.columns = columns
        return builder
    
    def update(self, data: Dict[str, Any]) -> PostgresQueryBuilder:
        """Update rows in the table."""
        builder = PostgresQueryBuilder(self.table_name, "UPDATE", self.connection)
        builder.data = data
        return builder
    
    def delete(self) -> PostgresQueryBuilder:
        """Delete rows from the table."""
        return PostgresQueryBuilder(self.table_name, "DELETE", self.connection)


class PostgresClient:
    """PostgreSQL client matching the Supabase client interface."""
    
    def __init__(self):
        self.connection = PostgresConnection.get_instance()
    
    def table(self, name: str) -> PostgresTableClient:
        """Get a table client for the specified table."""
        return PostgresTableClient(name, self.connection)


def get_postgres_client() -> PostgresClient:
    """Create and return a PostgreSQL client instance."""
    return PostgresClient()

