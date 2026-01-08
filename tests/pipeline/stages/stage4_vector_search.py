"""Vector search stage testing.

Stage 4: Query Qdrant with filters and retrieve raw results.

This stage:
- Takes a query embedding (or generates one from topics)
- Applies time range, language, and entity filters
- Queries Qdrant with retry logic
- Returns raw results with scores
"""

import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Literal, Optional

from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchText, MatchValue, Range

from config.settings import settings
from tests.pipeline.base import PipelineStage
from tests.pipeline.registry import register_stage
from tests.pipeline.stages.helpers import get_embedding_with_metadata


@register_stage
class VectorSearchStage(PipelineStage):
    """Test stage for Qdrant vector search.

    Input format:
        topics: List[str] - Topics to search for (will generate embedding)
        OR query_embedding: List[float] - Pre-generated embedding
        time_scope: str - "today", "week", or "custom"
        days_back: Optional[int] - Days for custom scope
        language: str - "id", "en", or "all"
        entities: Optional[List[str]] - Entity filters
        limit: int - Max results to fetch

    Output format:
        raw_results: List[Dict] - Raw results from Qdrant
        result_count: int - Number of results returned
        query_time_ms: float - Time for Qdrant query
        filters_applied: Dict - Summary of filters used
        score_range: Dict - Min/max scores
    """

    stage_name = "vector_search"
    stage_number = 4
    service_name = "news"

    def __init__(self, settings_override: Optional[Dict[str, Any]] = None):
        super().__init__(settings_override)
        self._client = None

    @property
    def client(self) -> QdrantClient:
        """Lazy-load Qdrant client."""
        if self._client is None:
            if settings.NEWS_QDRANT_API_KEY:
                self._client = QdrantClient(
                    url=settings.NEWS_QDRANT_URL,
                    api_key=settings.NEWS_QDRANT_API_KEY,
                    timeout=30,
                )
            else:
                self._client = QdrantClient(
                    url=settings.NEWS_QDRANT_URL,
                    timeout=30,
                )
        return self._client

    def _get_time_range(
        self,
        time_scope: Literal["today", "week", "custom"],
        days_back: Optional[int] = None,
    ) -> tuple[float, float]:
        """Get Unix timestamp range for time scope."""
        now = datetime.now()
        end_timestamp = now.timestamp()

        if time_scope == "today":
            start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
            start_timestamp = start_of_day.timestamp()
        elif time_scope == "custom" and days_back:
            days = max(1, min(30, days_back))
            start_time = now - timedelta(days=days)
            start_timestamp = start_time.timestamp()
        else:  # week
            start_of_week = now - timedelta(days=7)
            start_timestamp = start_of_week.timestamp()

        return start_timestamp, end_timestamp

    def _build_entity_filter(self, entities: List[str]) -> List[FieldCondition]:
        """Build entity filter conditions."""
        if not entities:
            return []

        conditions = []
        for entity in entities:
            entity_lower = entity.lower().strip()
            conditions.append(
                FieldCondition(key="metadata.ann_person", match=MatchText(text=entity_lower))
            )
            conditions.append(
                FieldCondition(key="metadata.ann_organization", match=MatchText(text=entity_lower))
            )
            conditions.append(
                FieldCondition(key="metadata.ann_location", match=MatchText(text=entity_lower))
            )
        return conditions

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute vector search."""
        # Get or generate embedding
        if "query_embedding" in input_data:
            query_embedding = input_data["query_embedding"]
            embedding_source = "provided"
        else:
            topics = input_data.get("topics", [])
            combined_query = " ".join(topics)
            query_text = f"Find a text passage that could answer below query:\n{combined_query}"
            query_embedding, _ = get_embedding_with_metadata(query_text)
            embedding_source = f"generated from topics: {topics}"

        # Get parameters
        time_scope = input_data.get("time_scope", "week")
        days_back = input_data.get("days_back")
        language = input_data.get("language", "id")
        entities = input_data.get("entities")
        limit = input_data.get("limit", 10)

        # Build time range
        start_ts, end_ts = self._get_time_range(time_scope, days_back)

        # Build must conditions
        must_conditions = [
            FieldCondition(
                key="metadata.timestamp",
                range=Range(gte=start_ts, lte=end_ts),
            )
        ]

        # Language filter
        if language != "all":
            must_conditions.append(
                FieldCondition(key="metadata.ann_lang", match=MatchValue(value=language))
            )

        # Entity filter (should/OR)
        should_conditions = self._build_entity_filter(entities) if entities else []

        # Build filter
        if should_conditions:
            query_filter = Filter(must=must_conditions, should=should_conditions)
        else:
            query_filter = Filter(must=must_conditions)

        # Execute query
        start = time.time()
        response = self.client.query_points(
            collection_name=settings.NEWS_QDRANT_COLLECTION,
            query=query_embedding,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        )
        query_time_ms = (time.time() - start) * 1000

        # Process results
        raw_results = []
        for point in response.points:
            payload = point.payload or {}
            metadata = payload.get("metadata", {})

            raw_results.append({
                "score": round(point.score, 4),
                "id": str(point.id),
                "title": metadata.get("title", ""),
                "source": metadata.get("source", ""),
                "language": metadata.get("ann_lang", ""),
                "timestamp": metadata.get("timestamp"),
                "persons": metadata.get("ann_person", []),
                "organizations": metadata.get("ann_organization", []),
                "locations": metadata.get("ann_location", []),
                "sentiment": metadata.get("ann_sentiment", ""),
            })

        # Calculate statistics
        scores = [r["score"] for r in raw_results]

        output = {
            "raw_results": raw_results,
            "result_count": len(raw_results),
            "query_time_ms": round(query_time_ms, 2),
            "embedding_source": embedding_source,
            "filters_applied": {
                "time_scope": time_scope,
                "days_back": days_back,
                "language": language,
                "entities": entities,
                "limit": limit,
            },
        }

        if scores:
            output["score_range"] = {
                "min": round(min(scores), 4),
                "max": round(max(scores), 4),
                "avg": round(sum(scores) / len(scores), 4),
            }

        return output

    def validate(
        self,
        output: Dict[str, Any],
        expected: Dict[str, Any],
    ) -> Dict[str, Dict[str, Any]]:
        """Validate vector search output."""
        assertions = {}

        # Result count checks
        if "min_results" in expected:
            assertions["min_results"] = {
                "expected": f">= {expected['min_results']}",
                "actual": output.get("result_count", 0),
                "pass": output.get("result_count", 0) >= expected["min_results"],
            }

        if "max_results" in expected:
            assertions["max_results"] = {
                "expected": f"<= {expected['max_results']}",
                "actual": output.get("result_count", 0),
                "pass": output.get("result_count", 0) <= expected["max_results"],
            }

        # Language check
        if "all_results_language" in expected:
            expected_lang = expected["all_results_language"]
            results = output.get("raw_results", [])
            all_match = all(r.get("language") == expected_lang for r in results)
            actual_langs = set(r.get("language") for r in results)
            assertions["all_results_language"] = {
                "expected": expected_lang,
                "actual": list(actual_langs),
                "pass": all_match if results else True,
            }

        # Entity presence check
        if "result_should_contain_entity" in expected and expected["result_should_contain_entity"]:
            results = output.get("raw_results", [])
            entities = output.get("filters_applied", {}).get("entities", [])
            if entities and results:
                # Check if any result contains any of the entities
                has_entity = False
                for r in results:
                    all_entities = (
                        r.get("persons", []) +
                        r.get("organizations", []) +
                        r.get("locations", [])
                    )
                    entity_str = " ".join(str(e).lower() for e in all_entities)
                    for e in entities:
                        if e.lower() in entity_str:
                            has_entity = True
                            break
                    if has_entity:
                        break
                assertions["result_should_contain_entity"] = {
                    "expected": "at least one result contains entity",
                    "actual": has_entity,
                    "pass": has_entity,
                }
            else:
                assertions["result_should_contain_entity"] = {
                    "expected": "at least one result contains entity",
                    "actual": "no results or no entities",
                    "pass": True,  # Vacuously true
                }

        # Query time check
        if "max_query_time_ms" in expected:
            actual_time = output.get("query_time_ms", float("inf"))
            assertions["max_query_time_ms"] = {
                "expected": f"<= {expected['max_query_time_ms']}ms",
                "actual": f"{actual_time}ms",
                "pass": actual_time <= expected["max_query_time_ms"],
            }

        # Score range check
        if "min_score_in_results" in expected:
            score_range = output.get("score_range", {})
            min_score = score_range.get("min", 0)
            assertions["min_score_in_results"] = {
                "expected": f">= {expected['min_score_in_results']}",
                "actual": min_score,
                "pass": min_score >= expected["min_score_in_results"],
            }

        return assertions
