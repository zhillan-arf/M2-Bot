"""Result filtering stage testing.

Stage 5: Filter raw Qdrant results by relevance score.

This stage:
- Takes raw Qdrant results as input
- Filters by minimum relevance score
- Extracts metadata from payloads
- Returns filtered article list with metadata
"""

from typing import Any, Dict, List

from tests.pipeline.base import PipelineStage
from tests.pipeline.registry import register_stage


# Default thresholds (matching news_service.py)
DEFAULT_MIN_SCORE = 0.6
HIGH_RELEVANCE_SCORE = 0.80


@register_stage
class FilteringStage(PipelineStage):
    """Test stage for result filtering.

    Input format:
        raw_results: List[Dict] - Raw results with score, title, source, etc.
        min_score: float - Minimum relevance score (default: 0.6)
        limit: int - Maximum results to return (default: 10)

    Output format:
        filtered_results: List[Dict] - Results that passed the score filter
        filtered_count: int - Number of results filtered out
        result_count: int - Number of results that passed
        highest_score: float - Highest score in filtered results
        lowest_score: float - Lowest score in filtered results
        avg_score: float - Average score of filtered results
        score_distribution: Dict - Count of results by score range
    """

    stage_name = "filtering"
    stage_number = 5
    service_name = "news"

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Filter raw results by relevance score."""
        raw_results = input_data.get("raw_results", [])
        min_score = input_data.get("min_score", DEFAULT_MIN_SCORE)
        limit = input_data.get("limit", 10)

        # Filter by score
        filtered_results = []
        filtered_out = []

        for result in raw_results:
            score = result.get("score", 0)
            if score >= min_score:
                filtered_results.append(result)
            else:
                filtered_out.append(result)

        # Apply limit
        filtered_results = filtered_results[:limit]

        # Calculate statistics
        scores = [r.get("score", 0) for r in filtered_results]
        filtered_out_scores = [r.get("score", 0) for r in filtered_out]

        # Score distribution
        distribution = {
            "high_0.80+": sum(1 for s in scores if s >= 0.80),
            "medium_0.65-0.80": sum(1 for s in scores if 0.65 <= s < 0.80),
            "low_0.60-0.65": sum(1 for s in scores if 0.60 <= s < 0.65),
            "below_threshold": len(filtered_out),
        }

        output = {
            "filtered_results": filtered_results,
            "result_count": len(filtered_results),
            "filtered_count": len(filtered_out),
            "min_score_used": min_score,
            "limit_used": limit,
            "score_distribution": distribution,
        }

        if scores:
            output["highest_score"] = round(max(scores), 4)
            output["lowest_score"] = round(min(scores), 4)
            output["avg_score"] = round(sum(scores) / len(scores), 4)

        if filtered_out_scores:
            output["filtered_out_highest"] = round(max(filtered_out_scores), 4)
            output["filtered_out_lowest"] = round(min(filtered_out_scores), 4)

        return output

    def validate(
        self,
        output: Dict[str, Any],
        expected: Dict[str, Any],
    ) -> Dict[str, Dict[str, Any]]:
        """Validate filtering output against expected values."""
        assertions = {}

        # Result count check
        if "result_count" in expected:
            assertions["result_count"] = {
                "expected": expected["result_count"],
                "actual": output.get("result_count"),
                "pass": output.get("result_count") == expected["result_count"],
            }

        # Filtered count check
        if "filtered_out_count" in expected:
            assertions["filtered_out_count"] = {
                "expected": expected["filtered_out_count"],
                "actual": output.get("filtered_count"),
                "pass": output.get("filtered_count") == expected["filtered_out_count"],
            }

        # Highest score check
        if "highest_score" in expected:
            actual = output.get("highest_score", 0)
            expected_val = expected["highest_score"]
            # Allow small floating point differences
            assertions["highest_score"] = {
                "expected": expected_val,
                "actual": actual,
                "pass": abs(actual - expected_val) < 0.0001,
            }

        # Lowest score check
        if "lowest_score" in expected:
            actual = output.get("lowest_score", 0)
            expected_val = expected["lowest_score"]
            assertions["lowest_score"] = {
                "expected": expected_val,
                "actual": actual,
                "pass": abs(actual - expected_val) < 0.0001,
            }

        # Min score threshold check (all results should be >= min_score)
        if "all_above_threshold" in expected and expected["all_above_threshold"]:
            min_score = output.get("min_score_used", DEFAULT_MIN_SCORE)
            lowest = output.get("lowest_score", 0)
            assertions["all_above_threshold"] = {
                "expected": f">= {min_score}",
                "actual": lowest,
                "pass": lowest >= min_score if output.get("result_count", 0) > 0 else True,
            }

        # Check no results above threshold were filtered
        if "no_valid_results_filtered" in expected and expected["no_valid_results_filtered"]:
            min_score = output.get("min_score_used", DEFAULT_MIN_SCORE)
            filtered_out_highest = output.get("filtered_out_highest", 0)
            assertions["no_valid_results_filtered"] = {
                "expected": f"filtered_out_highest < {min_score}",
                "actual": filtered_out_highest,
                "pass": filtered_out_highest < min_score if output.get("filtered_count", 0) > 0 else True,
            }

        # High relevance count check
        if "high_relevance_count" in expected:
            actual = output.get("score_distribution", {}).get("high_0.80+", 0)
            assertions["high_relevance_count"] = {
                "expected": expected["high_relevance_count"],
                "actual": actual,
                "pass": actual == expected["high_relevance_count"],
            }

        return assertions
