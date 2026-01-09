"""Task repository for CRUD operations and duplicate detection."""
from datetime import datetime, date
from typing import List, Optional, Dict, Any
from src.clients.database.db_factory import get_db_client
from src.clients.database.models import Task
from src.utils.nanoid import generate_id
from src.utils.date_utils import get_today, format_date, format_datetime
from src.utils.pipeline_logger import span
from src.clients.vector.qdrant_client import ensure_collection_exists, get_qdrant_client
from src.clients.vector.embeddings import generate_embedding
from qdrant_client.models import PointStruct
from qdrant_client import QdrantClient
from config.settings import settings


class TaskRepository:
    """Repository for managing tasks."""
    
    def __init__(self):
        self.db = get_db_client()
        self.qdrant = get_qdrant_client()
        self.collection_name = "tasks"
        # Ensure collection exists
        ensure_collection_exists(self.collection_name)
    
    def create_task(
        self,
        description: str,
        task_type: str,
        date_deadline: date,
        status: str = "wip",
        user_id: Optional[str] = None,
    ) -> Task:
        """Create a new task.
        
        Args:
            description: Task description
            task_type: Task type (personal or company)
            date_deadline: Task deadline date
            status: Task status (wip, completed, dropped)
            user_id: Discord user ID who owns this task
        """
        task_id = generate_id()
        date_created = datetime.now()
        
        task = Task(
            id=task_id,
            date_created=date_created,
            date_deadline=date_deadline,
            description=description,
            type=task_type,
            status=status,
            user_id=user_id,
        )
        
        # Store in Supabase
        task_data = {
            "id": task_id,
            "date_created": format_datetime(date_created),
            "date_deadline": format_date(date_deadline),
            "description": description,
            "type": task_type,
            "status": status,
        }
        if user_id:
            task_data["user_id"] = user_id
        
        self.db.table("tasks").insert(task_data).execute()
        
        # Store embedding in Qdrant for similarity search
        embedding = generate_embedding(description)
        self.qdrant.upsert(
            collection_name=self.collection_name,
            points=[
                PointStruct(
                    id=hash(task_id) % (2**63),  # Qdrant requires int64
                    vector=embedding,
                    payload={"task_id": task_id, "description": description},
                )
            ],
        )
        
        return task
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get a task by ID."""
        result = self.db.table("tasks").select("*").eq("id", task_id).execute()
        if result.data:
            data = result.data[0]
            return Task(
                id=data["id"],
                date_created=datetime.fromisoformat(data["date_created"].replace("Z", "+00:00")),
                date_deadline=date.fromisoformat(data["date_deadline"]),
                description=data["description"],
                type=data["type"],
                status=data["status"],
                user_id=data.get("user_id"),
            )
        return None
    
    def update_task_status(self, task_id: str, status: str) -> Optional[Task]:
        """Update task status."""
        self.db.table("tasks").update({"status": status}).eq("id", task_id).execute()
        return self.get_task(task_id)
    
    def update_task(
        self,
        task_id: str,
        description: Optional[str] = None,
        task_type: Optional[str] = None,
        date_deadline: Optional[date] = None,
        status: Optional[str] = None,
    ) -> Optional[Task]:
        """Update task fields. Re-indexes embedding if description changes.
        
        Args:
            task_id: The ID of the task to update
            description: New description (optional)
            task_type: New type - personal or company (optional)
            date_deadline: New deadline date (optional)
            status: New status - wip, completed, dropped (optional)
            
        Returns:
            Updated Task or None if task not found
        """
        # Build update dict with only non-None values
        updates = {}
        if description is not None:
            updates["description"] = description
        if task_type is not None:
            updates["type"] = task_type
        if date_deadline is not None:
            updates["date_deadline"] = format_date(date_deadline)
        if status is not None:
            updates["status"] = status
        
        if not updates:
            return self.get_task(task_id)
        
        # Update in Supabase
        self.db.table("tasks").update(updates).eq("id", task_id).execute()
        
        # Re-index embedding in Qdrant if description changed
        if description is not None:
            embedding = generate_embedding(description)
            self.qdrant.upsert(
                collection_name=self.collection_name,
                points=[
                    PointStruct(
                        id=hash(task_id) % (2**63),  # Same hash as create
                        vector=embedding,
                        payload={"task_id": task_id, "description": description},
                    )
                ],
            )
        
        return self.get_task(task_id)
    
    def get_tasks_by_date(self, target_date: date) -> List[Task]:
        """Get all tasks with deadline on a specific date."""
        result = self.db.table("tasks").select("*").eq("date_deadline", format_date(target_date)).execute()
        return [self._dict_to_task(data) for data in result.data]
    
    def get_tasks_by_week(self, week_start: date, week_end: date) -> List[Task]:
        """Get all tasks with deadline within a week range."""
        result = (
            self.db.table("tasks")
            .select("*")
            .gte("date_deadline", format_date(week_start))
            .lte("date_deadline", format_date(week_end))
            .execute()
        )
        return [self._dict_to_task(data) for data in result.data]
    
    def get_incomplete_tasks(self, target_date: Optional[date] = None, user_id: Optional[str] = None) -> List[Task]:
        """Get all incomplete tasks (wip status).
        
        Args:
            target_date: Optional date filter for deadline
            user_id: Optional user ID filter
        """
        query = self.db.table("tasks").select("*").in_("status", ["wip"])
        if target_date:
            query = query.eq("date_deadline", format_date(target_date))
        if user_id:
            query = query.eq("user_id", user_id)
        result = query.execute()
        return [self._dict_to_task(data) for data in result.data]
    
    def get_incomplete_tasks_this_week(self, user_id: Optional[str] = None) -> List[Task]:
        """Get all incomplete tasks for this week.
        
        Args:
            user_id: Optional user ID filter
        """
        from src.utils.date_utils import get_week_start, get_week_end
        week_start = get_week_start()
        week_end = get_week_end()
        query = (
            self.db.table("tasks")
            .select("*")
            .in_("status", ["wip"])
            .gte("date_deadline", format_date(week_start))
            .lte("date_deadline", format_date(week_end))
        )
        if user_id:
            query = query.eq("user_id", user_id)
        result = query.execute()
        return [self._dict_to_task(data) for data in result.data]
    
    def find_similar_tasks(self, description: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Find similar tasks using semantic search."""
        with span("task.search", "task") as search_span:
            embedding = generate_embedding(description)
            response = self.qdrant.query_points(
                collection_name=self.collection_name,
                query=embedding,
                limit=limit,
            )

            similar_tasks = []
            for point in response.points:
                task_id = point.payload.get("task_id") if point.payload else None
                if task_id:
                    task = self.get_task(task_id)
                    if task:
                        similar_tasks.append({
                            "task": task,
                            "score": point.score,
                        })

            # Log the search results
            scores = [t["score"] for t in similar_tasks]
            search_span.set_attributes({
                "query_length": len(description),
                "limit": limit,
                "results_count": len(similar_tasks),
                "avg_score": round(sum(scores) / len(scores), 4) if scores else 0,
                "score_range_min": round(min(scores), 4) if scores else 0,
                "score_range_max": round(max(scores), 4) if scores else 0,
            })

            return similar_tasks
    
    def _dict_to_task(self, data: Dict[str, Any]) -> Task:
        """Convert dictionary to Task model."""
        return Task(
            id=data["id"],
            date_created=datetime.fromisoformat(data["date_created"].replace("Z", "+00:00")),
            date_deadline=date.fromisoformat(data["date_deadline"]),
            description=data["description"],
            type=data["type"],
            status=data["status"],
            user_id=data.get("user_id"),
        )

