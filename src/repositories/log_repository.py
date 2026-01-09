"""Log repository for storing logs and extracting observations."""
from datetime import date
from typing import List, Dict, Any
from src.clients.database.db_factory import get_db_client
from src.clients.database.models import Log, Observation
from src.utils.nanoid import generate_id
from src.utils.date_utils import format_date
from src.utils.pipeline_logger import span
from src.clients.vector.qdrant_client import ensure_collection_exists, get_qdrant_client
from src.clients.vector.embeddings import generate_embedding
from qdrant_client.models import PointStruct
from config.settings import settings


class LogRepository:
    """Repository for managing logs and observations."""
    
    def __init__(self):
        self.db = get_db_client()
        self.qdrant = get_qdrant_client()
        self.collection_name = settings.QDRANT_OBSERVATIONS_COLLECTION
        ensure_collection_exists(self.collection_name)
    
    def create_log(self, log_date: date, content: str) -> Log:
        """Create a new log entry."""
        log_id = generate_id()
        
        log = Log(
            id=log_id,
            date=log_date,
            content=content,
        )
        
        self.db.table("logs").insert({
            "id": log_id,
            "date": format_date(log_date),
            "content": content,
        }).execute()
        
        return log
    
    def get_log(self, log_id: str) -> Log:
        """Get a log by ID."""
        result = self.db.table("logs").select("*").eq("id", log_id).execute()
        if result.data:
            data = result.data[0]
            return Log(
                id=data["id"],
                date=date.fromisoformat(data["date"]),
                content=data["content"],
            )
        raise ValueError(f"Log not found: {log_id}")
    
    def create_or_update_observation(
        self,
        obs_type: str,
        name: str,
        description: str,
        obs_date: date,
    ) -> Observation:
        """Create a new observation or update existing one."""
        # Check if observation exists
        result = (
            self.db.table("observations")
            .select("*")
            .eq("type", obs_type)
            .eq("name", name)
            .execute()
        )
        
        if result.data:
            # Update existing observation
            existing = result.data[0]
            existing_id = existing["id"]
            existing_desc = existing["description"]
            
            # Append new description
            updated_description = f"{existing_desc}\n\n{description}"
            
            self.db.table("observations").update({
                "description": updated_description,
                "updated_at": "now()",
            }).eq("id", existing_id).execute()
            
            obs = Observation(
                id=existing_id,
                date_created=date.fromisoformat(existing["date_created"]),
                type=obs_type,
                name=name,
                description=updated_description,
            )
            
            # Update embedding in Qdrant
            embedding = generate_embedding(f"{name}: {updated_description}")
            self.qdrant.upsert(
                collection_name=self.collection_name,
                points=[
                    PointStruct(
                        id=hash(existing_id) % (2**63),
                        vector=embedding,
                        payload={
                            "observation_id": existing_id,
                            "type": obs_type,
                            "name": name,
                            "description": updated_description,
                        },
                    )
                ],
            )
            
            return obs
        else:
            # Create new observation
            obs_id = generate_id()
            
            obs = Observation(
                id=obs_id,
                date_created=obs_date,
                type=obs_type,
                name=name,
                description=description,
            )
            
            self.db.table("observations").insert({
                "id": obs_id,
                "date_created": format_date(obs_date),
                "type": obs_type,
                "name": name,
                "description": description,
            }).execute()
            
            # Store embedding in Qdrant
            embedding = generate_embedding(f"{name}: {description}")
            self.qdrant.upsert(
                collection_name=self.collection_name,
                points=[
                    PointStruct(
                        id=hash(obs_id) % (2**63),
                        vector=embedding,
                        payload={
                            "observation_id": obs_id,
                            "type": obs_type,
                            "name": name,
                            "description": description,
                        },
                    )
                ],
            )
            
            return obs
    
    def search_observations(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Search observations using semantic search."""
        with span("log.observation_search", "log") as search_span:
            embedding = generate_embedding(query)
            response = self.qdrant.query_points(
                collection_name=self.collection_name,
                query=embedding,
                limit=limit,
            )

            observations = []
            for point in response.points:
                obs_id = point.payload.get("observation_id") if point.payload else None
                if obs_id:
                    obs_data = point.payload
                    observations.append({
                        "id": obs_id,
                        "type": obs_data.get("type"),
                        "name": obs_data.get("name"),
                        "description": obs_data.get("description"),
                        "score": point.score,
                    })

            # Log the search results
            scores = [o["score"] for o in observations]
            obs_types = {}
            for o in observations:
                t = o.get("type", "unknown")
                obs_types[t] = obs_types.get(t, 0) + 1

            search_span.set_attributes({
                "query_length": len(query),
                "limit": limit,
                "results_count": len(observations),
                "avg_score": round(sum(scores) / len(scores), 4) if scores else 0,
                "score_range_min": round(min(scores), 4) if scores else 0,
                "score_range_max": round(max(scores), 4) if scores else 0,
                "observation_types": obs_types,
            })

            return observations
    
    def get_observation(self, obs_id: str) -> Observation:
        """Get an observation by ID."""
        result = self.db.table("observations").select("*").eq("id", obs_id).execute()
        if result.data:
            data = result.data[0]
            return Observation(
                id=data["id"],
                date_created=date.fromisoformat(data["date_created"]),
                type=data["type"],
                name=data["name"],
                description=data["description"],
            )
        raise ValueError(f"Observation not found: {obs_id}")

