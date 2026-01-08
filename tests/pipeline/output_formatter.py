"""Output formatting for pipeline test results.

Supports two formats:
- Human-readable log format (.log)
- Machine-readable JSON format (.json) with sorted keys for diff-friendly output
"""

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from tests.pipeline.base import FixtureMetadata, TestResult


def format_log_output(
    stage_name: str,
    run_id: str,
    fixture_name: str,
    metadata: FixtureMetadata,
    results: List[TestResult],
) -> str:
    """Format test results as human-readable log output."""
    lines = []

    # Header
    lines.append("=" * 80)
    lines.append(f"PIPELINE STAGE TEST: {stage_name.replace('_', ' ').title()}")
    lines.append("=" * 80)
    lines.append(f"Run ID: {run_id}")
    lines.append(f"Fixture: {fixture_name}")
    lines.append(f"Service: {metadata.service}")
    lines.append(f"Description: {metadata.description}")
    lines.append(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("-" * 80)
    lines.append("")

    # Test cases
    for result in results:
        lines.append(f"TEST CASE: {result.case_id}")
        lines.append(f"  Name: {result.name}")
        lines.append(f"  Status: {result.status.upper()}")
        lines.append(f"  Duration: {result.duration_ms:.2f}ms")
        lines.append("")

        # Input
        lines.append("  INPUT:")
        for key, value in result.input.items():
            formatted_value = _format_value(value, indent=4)
            lines.append(f"    {key}: {formatted_value}")
        lines.append("")

        # Output
        lines.append("  OUTPUT:")
        if result.output:
            for key, value in result.output.items():
                formatted_value = _format_value(value, indent=4)
                lines.append(f"    {key}: {formatted_value}")
        else:
            lines.append("    (no output)")
        lines.append("")

        # Assertions
        if result.assertions:
            lines.append("  ASSERTIONS:")
            for name, assertion in result.assertions.items():
                status = "[PASS]" if assertion.get("pass") else "[FAIL]"
                expected = assertion.get("expected")
                actual = assertion.get("actual")
                lines.append(f"    {status} {name}")
                lines.append(f"           Expected: {_format_value(expected, indent=6)}")
                lines.append(f"           Actual:   {_format_value(actual, indent=6)}")
            lines.append("")

        # Error message
        if result.error_message:
            lines.append("  ERROR:")
            lines.append(f"    {result.error_message}")
            lines.append("")

        # Debug info
        if result.debug_info:
            lines.append("  DEBUG INFO:")
            for key, value in result.debug_info.items():
                formatted_value = _format_value(value, indent=4)
                lines.append(f"    {key}: {formatted_value}")
            lines.append("")

        lines.append("-" * 80)
        lines.append("")

    # Summary
    total = len(results)
    passed = sum(1 for r in results if r.status == "pass")
    failed = sum(1 for r in results if r.status == "fail")
    errors = sum(1 for r in results if r.status == "error")
    total_duration = sum(r.duration_ms for r in results)

    lines.append("SUMMARY:")
    lines.append(f"  Total:    {total}")
    lines.append(f"  Passed:   {passed}")
    lines.append(f"  Failed:   {failed}")
    lines.append(f"  Errors:   {errors}")
    lines.append(f"  Duration: {total_duration:.2f}ms")
    lines.append("")
    lines.append("=" * 80)

    return "\n".join(lines)


def format_json_output(
    stage_name: str,
    run_id: str,
    fixture_name: str,
    metadata: FixtureMetadata,
    results: List[TestResult],
) -> str:
    """Format test results as machine-readable JSON with sorted keys."""
    total = len(results)
    passed = sum(1 for r in results if r.status == "pass")
    failed = sum(1 for r in results if r.status == "fail")
    errors = sum(1 for r in results if r.status == "error")
    total_duration = sum(r.duration_ms for r in results)

    output = {
        "meta": {
            "run_id": run_id,
            "fixture": fixture_name,
            "service": metadata.service,
            "stage": stage_name,
            "description": metadata.description,
            "timestamp": datetime.now().isoformat(),
        },
        "results": [_result_to_dict(r) for r in results],
        "summary": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "errors": errors,
            "duration_ms": round(total_duration, 2),
        },
    }

    return json.dumps(output, indent=2, sort_keys=True, ensure_ascii=False)


def _result_to_dict(result: TestResult) -> Dict[str, Any]:
    """Convert TestResult to a serializable dictionary."""
    d = asdict(result)
    # Round duration for cleaner output
    d["duration_ms"] = round(d["duration_ms"], 2)
    # Remove None values for cleaner output
    return {k: v for k, v in d.items() if v is not None}


def _format_value(value: Any, indent: int = 0) -> str:
    """Format a value for log output."""
    if isinstance(value, list):
        if len(value) == 0:
            return "[]"
        if len(value) <= 5 and all(isinstance(v, (str, int, float)) for v in value):
            return str(value)
        # Multi-line for longer lists
        preview = value[:5]
        suffix = f", ... ({len(value) - 5} more)" if len(value) > 5 else ""
        return str(preview)[:-1] + suffix + "]"
    elif isinstance(value, dict):
        if len(value) == 0:
            return "{}"
        # Compact representation for small dicts
        if len(value) <= 3:
            return str(value)
        keys = list(value.keys())[:3]
        preview = {k: value[k] for k in keys}
        return f"{preview} ... ({len(value) - 3} more keys)"
    elif isinstance(value, str):
        if len(value) > 100:
            return f'"{value[:97]}..."'
        return f'"{value}"'
    elif isinstance(value, float):
        return f"{value:.4f}"
    else:
        return str(value)


def save_outputs(
    output_dir: Path,
    stage_name: str,
    run_id: str,
    fixture_name: str,
    metadata: FixtureMetadata,
    results: List[TestResult],
    output_format: str = "both",
) -> List[Path]:
    """Save test outputs to files.

    Args:
        output_dir: Base output directory
        stage_name: Name of the stage
        run_id: Unique run identifier
        fixture_name: Name of the fixture file
        metadata: Fixture metadata
        results: List of test results
        output_format: "log", "json", or "both"

    Returns:
        List of paths to created output files
    """
    # Create run directory
    run_dir = output_dir / run_id / f"stage{stage_name}"
    run_dir.mkdir(parents=True, exist_ok=True)

    base_name = Path(fixture_name).stem
    created_files = []

    if output_format in ("log", "both"):
        log_path = run_dir / f"{base_name}.log"
        log_content = format_log_output(stage_name, run_id, fixture_name, metadata, results)
        log_path.write_text(log_content, encoding="utf-8")
        created_files.append(log_path)

    if output_format in ("json", "both"):
        json_path = run_dir / f"{base_name}.json"
        json_content = format_json_output(stage_name, run_id, fixture_name, metadata, results)
        json_path.write_text(json_content, encoding="utf-8")
        created_files.append(json_path)

    return created_files


def print_summary(results: List[TestResult], verbose: bool = False) -> None:
    """Print a summary of test results to console."""
    total = len(results)
    passed = sum(1 for r in results if r.status == "pass")
    failed = sum(1 for r in results if r.status == "fail")
    errors = sum(1 for r in results if r.status == "error")

    print()
    for result in results:
        if result.status == "pass":
            status_icon = "\033[92m[PASS]\033[0m"  # Green
        elif result.status == "fail":
            status_icon = "\033[91m[FAIL]\033[0m"  # Red
        else:
            status_icon = "\033[93m[ERROR]\033[0m"  # Yellow

        print(f"  {status_icon} {result.case_id}: {result.name}")

        if verbose or result.status != "pass":
            if result.error_message:
                print(f"         Error: {result.error_message}")
            for name, assertion in result.assertions.items():
                if not assertion.get("pass"):
                    print(f"         {name}: expected {assertion.get('expected')}, got {assertion.get('actual')}")

    print()
    print(f"  Total: {total} | Passed: {passed} | Failed: {failed} | Errors: {errors}")
