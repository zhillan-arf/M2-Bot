"""Base abstraction for pipeline stage testing."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional
import time
import yaml


@dataclass
class TestCase:
    """A single test case."""

    id: str
    name: str
    input: Dict[str, Any]
    expected: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)


@dataclass
class TestResult:
    """Result of running a test case."""

    case_id: str
    name: str
    status: str  # "pass", "fail", "error", "skip"
    input: Dict[str, Any]
    output: Dict[str, Any]
    assertions: Dict[str, Dict[str, Any]]
    duration_ms: float
    error_message: Optional[str] = None
    debug_info: Optional[Dict[str, Any]] = None


@dataclass
class FixtureMetadata:
    """Metadata about a loaded fixture file."""

    stage: str
    description: str
    service: str
    settings: Dict[str, Any] = field(default_factory=dict)


class PipelineStage(ABC):
    """Base class for pipeline stage testing.

    Extend this class to create a testable stage for any service.

    Example:
        class EmbeddingStage(PipelineStage):
            stage_name = "embedding"
            stage_number = 3
            service_name = "news"

            def execute(self, input_data):
                # Generate embedding
                return {"embedding": [...], "dimensions": 1024}

            def validate(self, output, expected):
                return {
                    "dimensions": {
                        "expected": expected.get("embedding_dimensions"),
                        "actual": output.get("dimensions"),
                        "pass": output.get("dimensions") == expected.get("embedding_dimensions")
                    }
                }
    """

    # Override in subclass
    stage_name: str = "base"
    stage_number: int = 0
    service_name: str = "base"

    def __init__(self, settings: Optional[Dict[str, Any]] = None):
        self.settings = settings or {}

    @abstractmethod
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the stage with given input.

        Args:
            input_data: Input parameters from test fixture

        Returns:
            Output dictionary with stage results
        """
        pass

    @abstractmethod
    def validate(
        self,
        output: Dict[str, Any],
        expected: Dict[str, Any],
    ) -> Dict[str, Dict[str, Any]]:
        """Validate output against expected values.

        Args:
            output: Actual output from execute()
            expected: Expected values from test fixture

        Returns:
            Dictionary of assertion results:
            {
                "assertion_name": {
                    "expected": ...,
                    "actual": ...,
                    "pass": bool
                }
            }
        """
        pass

    def setup(self) -> None:
        """Optional setup before running tests. Override if needed."""
        pass

    def teardown(self) -> None:
        """Optional teardown after running tests. Override if needed."""
        pass

    def run_test_case(self, case: TestCase) -> TestResult:
        """Run a single test case."""
        start = time.time()

        try:
            output = self.execute(case.input)
            assertions = self.validate(output, case.expected)
            all_passed = all(a.get("pass", False) for a in assertions.values())
            status = "pass" if all_passed else "fail"
            error_message = None
        except Exception as e:
            output = {}
            assertions = {}
            status = "error"
            error_message = f"{type(e).__name__}: {e}"

        duration_ms = (time.time() - start) * 1000

        return TestResult(
            case_id=case.id,
            name=case.name,
            status=status,
            input=case.input,
            output=output,
            assertions=assertions,
            duration_ms=duration_ms,
            error_message=error_message,
        )

    def run_all(self, test_cases: List[TestCase]) -> List[TestResult]:
        """Run all test cases."""
        self.setup()
        try:
            results = []
            for case in test_cases:
                result = self.run_test_case(case)
                results.append(result)
            return results
        finally:
            self.teardown()

    @classmethod
    def get_fixtures_dir(cls, base_dir: Path) -> Path:
        """Get the fixtures directory for this stage."""
        return base_dir / f"stage{cls.stage_number}_{cls.stage_name}"

    @classmethod
    def load_fixture_file(cls, fixture_path: Path) -> tuple[FixtureMetadata, List[TestCase]]:
        """Load test cases from a single fixture file.

        Returns:
            Tuple of (metadata, test_cases)
        """
        with open(fixture_path) as f:
            data = yaml.safe_load(f)

        metadata = FixtureMetadata(
            stage=data.get("stage", cls.stage_name),
            description=data.get("description", ""),
            service=data.get("service", cls.service_name),
            settings=data.get("settings", {}),
        )

        test_cases = []
        for case_data in data.get("test_cases", []):
            test_cases.append(
                TestCase(
                    id=case_data["id"],
                    name=case_data["name"],
                    input=case_data["input"],
                    expected=case_data.get("expected", {}),
                    tags=case_data.get("tags", []),
                )
            )

        return metadata, test_cases

    @classmethod
    def load_fixtures(cls, fixtures_dir: Path) -> List[tuple[Path, FixtureMetadata, List[TestCase]]]:
        """Load all fixture files for this stage.

        Returns:
            List of (fixture_path, metadata, test_cases) tuples
        """
        stage_dir = cls.get_fixtures_dir(fixtures_dir)

        if not stage_dir.exists():
            return []

        results = []
        for fixture_file in sorted(stage_dir.glob("*.yaml")):
            metadata, test_cases = cls.load_fixture_file(fixture_file)
            results.append((fixture_file, metadata, test_cases))

        return results
