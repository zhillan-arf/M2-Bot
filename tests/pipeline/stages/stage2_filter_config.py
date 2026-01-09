"""Filter configuration and comparison stage testing.

Stage 2: Configure and compare different Qdrant metadata filter strategies.

This stage helps answer questions like:
- Does adding entity filters improve relevance?
- How does language filtering affect result quality?
- What's the tradeoff between filter strictness and result count?

It runs the same query with different filter configurations and compares results.
"""

import time
from typing import Any, Dict, List, Literal, Optional

from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchText, MatchValue, Range

from config.settings import settings
from tests.pipeline.base import PipelineStage
from tests.pipeline.registry import register_stage
from tests.pipeline.stages.helpers import get_embedding_with_metadata


@register_stage
class FilterConfigStage(PipelineStage):
    """Test stage for comparing metadata filter configurations.

    This stage runs the same query with multiple filter configurations
    to measure how different filters affect search results.

    Input format:
        topics: List[str] - Topics to search for
        time_scope: str - "today", "week", or "custom"
        days_back: Optional[int] - Days for custom scope
        language: str - "id", "en", or "all"
        entities: Optional[List[str]] - Entity filters to test
        limit: int - Max results per configuration
        configurations: List[str] - Which configs to compare:
            - "baseline" - No metadata filters (time only)
            - "language" - Add language filter
            - "entities" - Add entity filter (requires entities input)
            - "combined" - Both language and entity filters
            - "all" - Run all applicable configurations

    Output format:
        query_text: str - The query used
        configurations_tested: List[str] - Which configs were run
        results_by_config: Dict[str, Dict] - Results for each config
        comparison: Dict - Comparison metrics between configs
    """

    stage_name = "filter_config"
    stage_number = 2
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
        from datetime import datetime, timedelta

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

    def _run_search(
        self,
        query_embedding: List[float],
        time_filter: FieldCondition,
        language: Optional[str],
        entities: Optional[List[str]],
        limit: int,
    ) -> Dict[str, Any]:
        """Run a single search with given filter configuration."""
        must_conditions = [time_filter]

        # Language filter
        if language and language != "all":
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
        results = []
        for point in response.points:
            payload = point.payload or {}
            metadata = payload.get("metadata", {})
            results.append({
                "score": round(point.score, 4),
                "id": str(point.id),
                "title": metadata.get("title", ""),
                "source": metadata.get("source", ""),
                "language": metadata.get("ann_lang", ""),
                "persons": metadata.get("ann_person", []),
                "organizations": metadata.get("ann_organization", []),
                "locations": metadata.get("ann_location", []),
                "sentiment": metadata.get("ann_sentiment", ""),
                "category": metadata.get("ann_content_category", ""),
            })

        scores = [r["score"] for r in results]
        return {
            "results": results,
            "result_count": len(results),
            "query_time_ms": round(query_time_ms, 2),
            "score_stats": {
                "min": round(min(scores), 4) if scores else None,
                "max": round(max(scores), 4) if scores else None,
                "avg": round(sum(scores) / len(scores), 4) if scores else None,
            },
            "filters_used": {
                "language": language,
                "entities": entities,
            },
        }

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute filter configuration comparison."""
        # Get input parameters
        topics = input_data.get("topics", [])
        time_scope = input_data.get("time_scope", "week")
        days_back = input_data.get("days_back")
        language = input_data.get("language", "id")
        entities = input_data.get("entities")
        limit = input_data.get("limit", 10)
        configurations = input_data.get("configurations", ["all"])

        # Generate embedding once
        combined_query = " ".join(topics)
        query_text = f"Find a text passage that could answer below query:\n{combined_query}"
        query_embedding, _ = get_embedding_with_metadata(query_text)

        # Build time filter (always applied)
        start_ts, end_ts = self._get_time_range(time_scope, days_back)
        time_filter = FieldCondition(
            key="metadata.timestamp",
            range=Range(gte=start_ts, lte=end_ts),
        )

        # Determine which configurations to run
        if "all" in configurations:
            configs_to_run = ["baseline", "language"]
            if entities:
                configs_to_run.extend(["entities", "combined"])
        else:
            configs_to_run = configurations

        # Run each configuration
        results_by_config = {}

        for config in configs_to_run:
            if config == "baseline":
                # Time filter only, no language or entity filters
                result = self._run_search(
                    query_embedding, time_filter, None, None, limit
                )
            elif config == "language":
                # Time + language filter
                result = self._run_search(
                    query_embedding, time_filter, language, None, limit
                )
            elif config == "entities":
                # Time + entity filter (no language)
                if entities:
                    result = self._run_search(
                        query_embedding, time_filter, None, entities, limit
                    )
                else:
                    continue  # Skip if no entities provided
            elif config == "combined":
                # Time + language + entity filters
                if entities:
                    result = self._run_search(
                        query_embedding, time_filter, language, entities, limit
                    )
                else:
                    continue  # Skip if no entities provided
            else:
                continue  # Unknown config

            results_by_config[config] = result

        # Build comparison metrics
        comparison = self._build_comparison(results_by_config)

        return {
            "query_text": query_text,
            "topics": topics,
            "configurations_tested": list(results_by_config.keys()),
            "results_by_config": results_by_config,
            "comparison": comparison,
        }

    def _build_comparison(self, results_by_config: Dict[str, Dict]) -> Dict[str, Any]:
        """Build comparison metrics between configurations."""
        if len(results_by_config) < 2:
            return {"note": "Need at least 2 configurations to compare"}

        comparison = {
            "result_counts": {},
            "avg_scores": {},
            "top_score": {},
            "query_times_ms": {},
        }

        for config, data in results_by_config.items():
            comparison["result_counts"][config] = data["result_count"]
            comparison["avg_scores"][config] = data["score_stats"]["avg"]
            comparison["top_score"][config] = data["score_stats"]["max"]
            comparison["query_times_ms"][config] = data["query_time_ms"]

        # Calculate overlaps between configurations
        config_names = list(results_by_config.keys())
        if len(config_names) >= 2:
            baseline_ids = set()
            if "baseline" in results_by_config:
                baseline_ids = {r["id"] for r in results_by_config["baseline"]["results"]}

            comparison["overlap_with_baseline"] = {}
            for config in config_names:
                if config == "baseline":
                    continue
                config_ids = {r["id"] for r in results_by_config[config]["results"]}
                if baseline_ids:
                    overlap = len(baseline_ids & config_ids)
                    comparison["overlap_with_baseline"][config] = {
                        "count": overlap,
                        "baseline_total": len(baseline_ids),
                        "config_total": len(config_ids),
                        "overlap_pct_of_baseline": round(
                            overlap / len(baseline_ids) * 100, 1
                        ) if baseline_ids else 0,
                    }

        # Determine best config by avg score
        if comparison["avg_scores"]:
            valid_scores = {k: v for k, v in comparison["avg_scores"].items() if v is not None}
            if valid_scores:
                best_config = max(valid_scores, key=lambda k: valid_scores[k])
                comparison["best_by_avg_score"] = best_config

        return comparison

    def validate(
        self,
        output: Dict[str, Any],
        expected: Dict[str, Any],
    ) -> Dict[str, Dict[str, Any]]:
        """Validate filter configuration comparison output."""
        assertions = {}

        # Check that expected configurations were tested
        if "min_configurations" in expected:
            actual_count = len(output.get("configurations_tested", []))
            assertions["min_configurations"] = {
                "expected": f">= {expected['min_configurations']}",
                "actual": actual_count,
                "pass": actual_count >= expected["min_configurations"],
            }

        # Check if filtering improved scores
        if "filter_improves_avg_score" in expected:
            comparison = output.get("comparison", {})
            avg_scores = comparison.get("avg_scores", {})
            baseline_score = avg_scores.get("baseline")
            filter_configs = ["language", "entities", "combined"]
            improved = False
            improvement_details = {}

            for config in filter_configs:
                if config in avg_scores and avg_scores[config] is not None:
                    if baseline_score is not None:
                        diff = avg_scores[config] - baseline_score
                        improvement_details[config] = round(diff, 4)
                        if diff > 0:
                            improved = True

            assertions["filter_improves_avg_score"] = {
                "expected": expected["filter_improves_avg_score"],
                "actual": improved,
                "details": improvement_details,
                "pass": improved == expected["filter_improves_avg_score"],
            }

        # Check language filter effectiveness
        if "language_filter_all_match" in expected:
            language_results = output.get("results_by_config", {}).get("language", {})
            expected_lang = expected.get("expected_language", "id")
            results = language_results.get("results", [])
            all_match = all(r.get("language") == expected_lang for r in results)
            actual_langs = list(set(r.get("language") for r in results))

            assertions["language_filter_all_match"] = {
                "expected": f"all results in '{expected_lang}'",
                "actual": actual_langs,
                "pass": all_match if results else True,
            }

        # Check entity filter effectiveness
        if "entity_filter_has_matches" in expected:
            entity_results = output.get("results_by_config", {}).get("entities", {})
            if entity_results:
                results = entity_results.get("results", [])
                entities = entity_results.get("filters_used", {}).get("entities", [])
                has_entity_match = False

                for r in results:
                    all_entities = (
                        r.get("persons", [])
                        + r.get("organizations", [])
                        + r.get("locations", [])
                    )
                    entity_str = " ".join(str(e).lower() for e in all_entities)
                    for e in (entities or []):
                        if e.lower() in entity_str:
                            has_entity_match = True
                            break
                    if has_entity_match:
                        break

                assertions["entity_filter_has_matches"] = {
                    "expected": expected["entity_filter_has_matches"],
                    "actual": has_entity_match,
                    "pass": has_entity_match == expected["entity_filter_has_matches"],
                }
            else:
                assertions["entity_filter_has_matches"] = {
                    "expected": expected["entity_filter_has_matches"],
                    "actual": "entity config not run",
                    "pass": True,  # Vacuously true if not applicable
                }

        # Check result count difference
        if "baseline_has_more_results" in expected:
            comparison = output.get("comparison", {})
            result_counts = comparison.get("result_counts", {})
            baseline_count = result_counts.get("baseline", 0)

            other_counts = [v for k, v in result_counts.items() if k != "baseline"]
            baseline_has_more = all(baseline_count >= c for c in other_counts) if other_counts else True

            assertions["baseline_has_more_results"] = {
                "expected": expected["baseline_has_more_results"],
                "actual": baseline_has_more,
                "details": result_counts,
                "pass": baseline_has_more == expected["baseline_has_more_results"],
            }

        # Check overlap percentage
        if "min_overlap_pct_with_baseline" in expected:
            comparison = output.get("comparison", {})
            overlap_data = comparison.get("overlap_with_baseline", {})
            min_expected = expected["min_overlap_pct_with_baseline"]

            actual_overlaps = {}
            all_meet_min = True
            for config, data in overlap_data.items():
                pct = data.get("overlap_pct_of_baseline", 0)
                actual_overlaps[config] = pct
                if pct < min_expected:
                    all_meet_min = False

            assertions["min_overlap_pct_with_baseline"] = {
                "expected": f">= {min_expected}%",
                "actual": actual_overlaps,
                "pass": all_meet_min,
            }

        return assertions