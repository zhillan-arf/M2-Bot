"""Stage registry for pipeline testing.

This module holds the registry of available stages.
Stages register themselves by importing and using the register_stage decorator.
"""

from typing import Dict, Type

from tests.pipeline.base import PipelineStage

# Registry of available stages (by name and number)
STAGE_REGISTRY: Dict[str, Type[PipelineStage]] = {}


def register_stage(stage_class: Type[PipelineStage]) -> Type[PipelineStage]:
    """Register a stage class in the registry.

    Usage:
        @register_stage
        class MyStage(PipelineStage):
            stage_name = "my_stage"
            stage_number = 1
            ...
    """
    STAGE_REGISTRY[stage_class.stage_name] = stage_class
    STAGE_REGISTRY[str(stage_class.stage_number)] = stage_class
    return stage_class


def get_stage(stage_id: str) -> Type[PipelineStage] | None:
    """Get a stage class by name or number."""
    return STAGE_REGISTRY.get(stage_id)


def get_all_stages() -> list[Type[PipelineStage]]:
    """Get all unique registered stages."""
    seen = set()
    stages = []
    for stage_class in STAGE_REGISTRY.values():
        if stage_class.stage_name not in seen:
            seen.add(stage_class.stage_name)
            stages.append(stage_class)
    return sorted(stages, key=lambda s: s.stage_number)


def load_stages() -> None:
    """Load all stage implementations to trigger registration."""
    try:
        from tests.pipeline.stages import stage1_input_parsing
        from tests.pipeline.stages import stage2_filter_config
        from tests.pipeline.stages import stage3_embedding
        from tests.pipeline.stages import stage4_vector_search
        from tests.pipeline.stages import stage5_filtering
        from tests.pipeline.stages import stage6_summarization
    except ImportError as e:
        print(f"Warning: Could not import some stages: {e}")
