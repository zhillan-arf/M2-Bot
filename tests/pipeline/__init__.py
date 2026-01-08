"""Pipeline stage testing framework.

This framework allows testing individual pipeline stages in isolation,
with structured logging and diff-friendly output for debugging.

Usage:
    uv run python -m tests.pipeline.runner --stage embedding
    uv run python -m tests.pipeline.runner --stage 3 --case basic_topic
    uv run python -m tests.pipeline.runner --list
"""

from tests.pipeline.base import PipelineStage, TestCase, TestResult

__all__ = ["PipelineStage", "TestCase", "TestResult"]
