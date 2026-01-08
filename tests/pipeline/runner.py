"""CLI test runner for pipeline stage testing.

Usage:
    uv run python -m tests.pipeline.runner --list
    uv run python -m tests.pipeline.runner --stage embedding
    uv run python -m tests.pipeline.runner --stage 3 --case basic_topic
    uv run python -m tests.pipeline.runner --stage embedding --diff outputs/20260108_100000/
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, Type

from tests.pipeline.base import PipelineStage
from tests.pipeline.output_formatter import print_summary, save_outputs
from tests.pipeline.registry import get_all_stages, get_stage, load_stages


def list_stages() -> None:
    """List all available stages and their fixtures."""
    print("\nAvailable Pipeline Stages:")
    print("=" * 60)

    fixtures_dir = Path(__file__).parent / "fixtures"

    for stage_class in get_all_stages():
        print(f"\n  Stage {stage_class.stage_number}: {stage_class.stage_name}")
        print(f"    Service: {stage_class.service_name}")

        # List fixtures
        stage_fixtures_dir = stage_class.get_fixtures_dir(fixtures_dir)
        if stage_fixtures_dir.exists():
            fixture_files = list(stage_fixtures_dir.glob("*.yaml"))
            if fixture_files:
                print("    Fixtures:")
                for f in sorted(fixture_files):
                    print(f"      - {f.name}")
            else:
                print("    Fixtures: (none)")
        else:
            print("    Fixtures: (directory not found)")

    print("\n" + "=" * 60)
    print("\nUsage examples:")
    print("  uv run python -m tests.pipeline.runner --stage embedding")
    print("  uv run python -m tests.pipeline.runner --stage 3 --case basic_topic")
    print()


def run_stage(
    stage_class: Type[PipelineStage],
    fixture: Optional[str] = None,
    case_id: Optional[str] = None,
    output_format: str = "both",
    verbose: bool = False,
) -> bool:
    """Run tests for a stage.

    Returns:
        True if all tests passed, False otherwise
    """
    fixtures_dir = Path(__file__).parent / "fixtures"
    outputs_dir = Path(__file__).parent / "outputs"
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Load fixtures
    all_fixtures = stage_class.load_fixtures(fixtures_dir)

    if not all_fixtures:
        print(f"\nNo fixtures found for stage: {stage_class.stage_name}")
        print(f"Expected directory: {stage_class.get_fixtures_dir(fixtures_dir)}")
        return False

    # Filter to specific fixture if requested
    if fixture:
        all_fixtures = [(p, m, c) for p, m, c in all_fixtures if p.name == fixture or p.stem == fixture]
        if not all_fixtures:
            print(f"\nFixture not found: {fixture}")
            return False

    all_passed = True
    stage = stage_class()

    for fixture_path, metadata, test_cases in all_fixtures:
        print(f"\n{'=' * 60}")
        print(f"Running: {stage_class.stage_name} / {fixture_path.name}")
        print(f"{'=' * 60}")

        # Filter to specific case if requested
        if case_id:
            test_cases = [c for c in test_cases if c.id == case_id]
            if not test_cases:
                print(f"Test case not found: {case_id}")
                continue

        # Run tests
        results = stage.run_all(test_cases)

        # Print summary
        print_summary(results, verbose=verbose)

        # Check if all passed
        if any(r.status != "pass" for r in results):
            all_passed = False

        # Save outputs
        if output_format != "none":
            output_files = save_outputs(
                outputs_dir,
                stage_class.stage_name,
                run_id,
                fixture_path.name,
                metadata,
                results,
                output_format,
            )
            print(f"\n  Output saved to:")
            for f in output_files:
                print(f"    {f}")

    return all_passed


def compare_runs(stage_id: str, diff_dir: str) -> None:
    """Compare current run with a previous run."""
    stage_class = get_stage(stage_id)
    if not stage_class:
        print(f"Unknown stage: {stage_id}")
        return

    diff_path = Path(diff_dir)
    if not diff_path.exists():
        print(f"Directory not found: {diff_dir}")
        return

    print(f"\nComparing with: {diff_path}")
    print("Use 'diff' or 'git diff --no-index' to compare output files")
    print(f"\nExample:")
    print(f"  diff {diff_path}/stage{stage_class.stage_name}/*.json outputs/LATEST/stage{stage_class.stage_name}/*.json")


def main():
    parser = argparse.ArgumentParser(
        description="Pipeline Stage Test Runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --list                           List all stages and fixtures
  %(prog)s --stage embedding                Run all embedding tests
  %(prog)s --stage 3 --case basic_topic     Run specific test case
  %(prog)s --stage embedding --verbose      Show detailed output
        """,
    )

    parser.add_argument(
        "--stage",
        "-s",
        help="Stage to test (name or number, e.g., 'embedding' or '3')",
    )
    parser.add_argument(
        "--fixture",
        "-f",
        help="Specific fixture file to run (e.g., 'sample_queries.yaml')",
    )
    parser.add_argument(
        "--case",
        "-c",
        help="Specific test case ID to run",
    )
    parser.add_argument(
        "--output",
        "-o",
        choices=["log", "json", "both", "none"],
        default="both",
        help="Output format (default: both)",
    )
    parser.add_argument(
        "--diff",
        "-d",
        help="Compare with previous run directory",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Verbose output",
    )
    parser.add_argument(
        "--list",
        "-l",
        action="store_true",
        help="List available stages and fixtures",
    )

    args = parser.parse_args()

    # Load stages
    load_stages()

    if args.list:
        list_stages()
        return 0

    if not args.stage:
        parser.print_help()
        return 1

    stage_class = get_stage(args.stage)
    if not stage_class:
        print(f"Unknown stage: {args.stage}")
        print("Use --list to see available stages")
        return 1

    if args.diff:
        compare_runs(args.stage, args.diff)
        return 0

    success = run_stage(
        stage_class,
        fixture=args.fixture,
        case_id=args.case,
        output_format=args.output,
        verbose=args.verbose,
    )

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
