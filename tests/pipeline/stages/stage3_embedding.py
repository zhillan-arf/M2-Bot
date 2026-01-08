"""Embedding generation stage testing.

Stage 3: Convert query text to embedding vector using the news embedding service.

This stage:
- Takes topics as input
- Combines them with a retrieval prompt format
- Generates an embedding using the news embedding service
- Optionally compares against a reference embedding from Qdrant
"""

import time
from typing import Any, Dict, List

from tests.pipeline.base import PipelineStage
from tests.pipeline.registry import register_stage
from tests.pipeline.stages.helpers import (
    cosine_similarity,
    embedding_hash,
    embedding_preview,
    fetch_point_from_qdrant,
    get_embedding_with_metadata,
    get_relevance_interpretation,
)


@register_stage
class EmbeddingStage(PipelineStage):
    """Test stage for embedding generation.

    Input format:
        topics: List[str] - Topics to combine into query
        reference_point_id: Optional[str] - Qdrant point ID to compare against

    Output format:
        query_text: str - The formatted query text
        embedding_dimensions: int - Dimension of the embedding vector
        embedding_hash: str - Hash for comparison
        embedding_preview: List - First/last few values
        generation_time_ms: float - Time to generate embedding
        model_used: str - Model name returned by service
        reference_similarity: Optional[float] - Cosine similarity to reference
        reference_title: Optional[str] - Title of reference article
    """

    stage_name = "embedding"
    stage_number = 3
    service_name = "news"

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate embedding for given input topics."""
        topics = input_data.get("topics", [])

        # Combine topics into query (same format as NewsService)
        combined_query = " ".join(topics)
        query_text = f"Find a text passage that could answer below query:\n{combined_query}"

        # Generate embedding
        start = time.time()
        embedding, model_used = get_embedding_with_metadata(query_text)
        generation_time_ms = (time.time() - start) * 1000

        output = {
            "query_text": query_text,
            "embedding_dimensions": len(embedding),
            "embedding_hash": embedding_hash(embedding),
            "embedding_preview": embedding_preview(embedding),
            "generation_time_ms": round(generation_time_ms, 2),
            "model_used": model_used,
        }

        # Compare against reference if provided
        if "reference_point_id" in input_data:
            try:
                point = fetch_point_from_qdrant(input_data["reference_point_id"])
                ref_embedding = point["vector"]
                metadata = point.get("payload", {}).get("metadata", {})

                similarity = cosine_similarity(embedding, ref_embedding)
                output["reference_similarity"] = round(similarity, 4)
                output["reference_title"] = metadata.get("title", "")
                output["reference_interpretation"] = get_relevance_interpretation(similarity)
            except Exception as e:
                output["reference_error"] = str(e)

        return output

    def validate(
        self,
        output: Dict[str, Any],
        expected: Dict[str, Any],
    ) -> Dict[str, Dict[str, Any]]:
        """Validate embedding output against expected values."""
        assertions = {}

        # Dimension check
        if "embedding_dimensions" in expected:
            assertions["embedding_dimensions"] = {
                "expected": expected["embedding_dimensions"],
                "actual": output.get("embedding_dimensions"),
                "pass": output.get("embedding_dimensions") == expected["embedding_dimensions"],
            }

        # Query format check
        if "query_format" in expected:
            assertions["query_format"] = {
                "expected": expected["query_format"],
                "actual": output.get("query_text"),
                "pass": output.get("query_text") == expected["query_format"],
            }

        # Query contains check (partial match)
        if "query_contains" in expected:
            query_text = output.get("query_text", "")
            contains = expected["query_contains"]
            assertions["query_contains"] = {
                "expected": f"contains '{contains}'",
                "actual": query_text,
                "pass": contains in query_text,
            }

        # Model check
        if "model" in expected:
            assertions["model"] = {
                "expected": expected["model"],
                "actual": output.get("model_used"),
                "pass": output.get("model_used") == expected["model"],
            }

        # Reference similarity check (for debugging)
        if "min_similarity_to_reference" in expected:
            actual_sim = output.get("reference_similarity", 0)
            expected_min = expected["min_similarity_to_reference"]
            assertions["min_similarity_to_reference"] = {
                "expected": f">= {expected_min}",
                "actual": actual_sim,
                "pass": actual_sim >= expected_min,
            }

        # Max time check (performance)
        if "max_generation_time_ms" in expected:
            actual_time = output.get("generation_time_ms", float("inf"))
            max_time = expected["max_generation_time_ms"]
            assertions["max_generation_time_ms"] = {
                "expected": f"<= {max_time}ms",
                "actual": f"{actual_time}ms",
                "pass": actual_time <= max_time,
            }

        # Embedding hash check (for reproducibility testing)
        if "embedding_hash" in expected:
            assertions["embedding_hash"] = {
                "expected": expected["embedding_hash"],
                "actual": output.get("embedding_hash"),
                "pass": output.get("embedding_hash") == expected["embedding_hash"],
            }

        return assertions
