import ast
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from evalid.adapters.markdown_classification_report import (
    MarkdownClassificationReportWriter,
)
from evalid.adapters.markdown_report import MarkdownReportWriter
from evalid.adapters.promptfoo_json import (
    PromptfooClassificationReader,
    PromptfooJsonReader,
)
from evalid.adapters.promptfoo_runner import PromptfooLocalRunner
from evalid.application.compare_classifications import (
    ClassificationComparisonService,
)
from evalid.application.compare_runs import ComparisonService
from evalid.domain.analysis import ComparisonResult
from evalid.domain.classification import ClassificationDesign
from evalid.domain.evaluation import CaseResult, EvaluationRun
from evalid.statistics.analyzer import StatisticalComparisonAnalyzer
from evalid.statistics.classification import StatisticalClassificationAnalyzer


def _write_export(path: Path, rows: list[dict[str, object]]) -> Path:
    path.write_text(
        json.dumps({"evalId": "local-eval", "results": {"version": 3, "results": rows}}),
        encoding="utf-8",
    )
    return path


def _row(
    case_id: str,
    *,
    passed: bool,
    score: float | None = None,
    error: bool = False,
) -> dict[str, object]:
    row: dict[str, object] = {
        "testCase": {
            "metadata": {"case_id": case_id},
            "vars": {"prompt": "PRIVATE_PROMPT_9f27"},
        },
        "success": passed,
        "score": score,
        "response": {"output": "PRIVATE_RESPONSE_b81a"},
    }
    if error:
        row["failureReason"] = "provider_error"
    return row


def _classification_row(
    case_id: str,
    actual: str,
    predicted: str,
    *,
    passed: bool,
    error: bool = False,
) -> dict[str, object]:
    row: dict[str, object] = {
        "testCase": {
            "metadata": {"case_id": case_id, "actual_label": actual},
            "vars": {"prompt": "PRIVATE_CLASSIFICATION_PROMPT_2a41"},
        },
        "success": passed,
        "response": {"output": predicted},
    }
    if error:
        row["failureReason"] = "provider_error"
    return row


def test_cycle_zero_comparison_reports_paired_rates_scores_and_error_coverage(
    tmp_path: Path,
) -> None:
    baseline_path = _write_export(
        tmp_path / "baseline.json",
        [
            _row("a", passed=True, score=0.7),
            _row("b", passed=False, score=0.2),
            _row("c", passed=True, score=0.9, error=True),
        ],
    )
    candidate_path = _write_export(
        tmp_path / "candidate.json",
        [
            _row("a", passed=True, score=0.8),
            _row("b", passed=True, score=0.8),
            _row("c", passed=False, score=0.1),
        ],
    )
    report_path = tmp_path / "report.md"
    service = ComparisonService(
        PromptfooJsonReader(), StatisticalComparisonAnalyzer(), MarkdownReportWriter()
    )

    result = service.compare(baseline_path, candidate_path, bootstrap_iterations=100, seed=3)
    service.write_report(result, report_path)
    report = report_path.read_text(encoding="utf-8")

    assert result.baseline.passes == 1
    assert result.baseline.failures == 1
    assert result.baseline.errors == 1
    assert result.baseline.evaluated_count == 2
    assert result.paired_count == 2
    assert result.excluded_error_pairs == 1
    assert result.score_interval is not None
    assert report.count("Wilson") >= 1
    assert "2/3" in report
    assert "excluded because at least one run errored: 1" in report
    assert "## Plain-language summary" in report
    assert "remains uncertain" in report
    assert "No practical decision margin was provided" in report
    assert "representative" in report
    assert "PRIVATE_PROMPT_9f27" not in report
    assert "PRIVATE_RESPONSE_b81a" not in report


def test_comparison_report_explains_interval_above_no_change(
    tmp_path: Path,
) -> None:
    baseline_path = _write_export(
        tmp_path / "baseline-clear.json",
        [_row("a", passed=False), _row("b", passed=False)],
    )
    candidate_path = _write_export(
        tmp_path / "candidate-clear.json",
        [_row("a", passed=True), _row("b", passed=True)],
    )
    report_path = tmp_path / "comparison-clear.md"
    service = ComparisonService(
        PromptfooJsonReader(), StatisticalComparisonAnalyzer(), MarkdownReportWriter()
    )

    result = service.compare(baseline_path, candidate_path, bootstrap_iterations=100)
    service.write_report(result, report_path)
    report = report_path.read_text(encoding="utf-8")

    assert "interval lies entirely above no change" in report
    assert "Exact two-sided McNemar p-value" in report
    assert "No practical decision margin was provided" in report


def test_promptfoo_reader_retains_only_case_identity_status_and_score(
    tmp_path: Path,
) -> None:
    source = _write_export(
        tmp_path / "private.json",
        [_row("safe-case-id", passed=True, score=0.4)],
    )

    run = PromptfooJsonReader().read(source)

    assert run.label == "private"
    assert run.eval_id == "local-eval"
    assert len(run.cases) == 1
    assert run.cases[0].case_id == "safe-case-id"
    assert "PRIVATE_PROMPT_9f27" not in repr(run)
    assert "PRIVATE_RESPONSE_b81a" not in repr(run)


def test_promptfoo_reader_rejects_repeated_case_ids(tmp_path: Path) -> None:
    source = _write_export(
        tmp_path / "duplicate.json",
        [_row("same", passed=True), _row("same", passed=False)],
    )

    with pytest.raises(ValueError, match="repeated case_id"):
        PromptfooJsonReader().read(source)


def test_classification_flow_reports_labels_without_private_prompt_content(
    tmp_path: Path,
) -> None:
    baseline_path = _write_export(
        tmp_path / "class-baseline.json",
        [
            _classification_row("1", "yes", "yes", passed=True),
            _classification_row("2", "no", "yes", passed=False),
            _classification_row("3", "yes", "no", passed=False),
            _classification_row("4", "no", "no", passed=True, error=True),
        ],
    )
    candidate_path = _write_export(
        tmp_path / "class-candidate.json",
        [
            _classification_row("1", "yes", "yes", passed=True),
            _classification_row("2", "no", "no", passed=True),
            _classification_row("3", "yes", "no", passed=False),
            _classification_row("4", "no", "no", passed=True),
        ],
    )
    report_path = tmp_path / "classification.md"
    service = ClassificationComparisonService(
        PromptfooClassificationReader(),
        StatisticalClassificationAnalyzer(),
        MarkdownClassificationReportWriter(),
    )

    design = ClassificationDesign("binary", ("yes", "no"), "yes")
    result = service.compare(
        baseline_path, candidate_path, design, bootstrap_iterations=100, seed=5
    )
    service.write_report(result, report_path)
    report = report_path.read_text(encoding="utf-8")

    assert result.paired_count == 3
    assert result.excluded_error_pairs == 1
    assert "| TP | FP | TN | FN |" in report
    assert "d′" in report
    assert "PRIVATE_CLASSIFICATION_PROMPT_2a41" not in report


def test_comparison_rejects_runs_with_different_case_ids() -> None:
    baseline = EvaluationRun("baseline", None, (CaseResult("one", "pass", 1.0),))
    candidate = EvaluationRun("candidate", None, (CaseResult("two", "pass", 1.0),))

    with pytest.raises(ValueError, match="different case IDs"):
        StatisticalComparisonAnalyzer().compare(baseline, candidate, 0.95, 100, 1)


def test_statistics_modules_do_not_import_runtime_adapters() -> None:
    statistics_dir = Path(__file__).parents[1] / "src" / "evalid" / "statistics"
    imported_modules: set[str] = set()
    for source in statistics_dir.glob("*.py"):
        tree = ast.parse(source.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_modules.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_modules.add(node.module)

    assert not any(
        module.startswith(("evalid.adapters", "promptfoo", "pathlib"))
        or "markdown_report" in module
        for module in imported_modules
    )


def test_local_runner_fails_with_actionable_message_when_node_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shutil, "which", _which_missing)

    with pytest.raises(RuntimeError, match="Node.js is missing"):
        PromptfooLocalRunner().run(tmp_path / "results.json", tmp_path)


def test_local_runner_fails_without_promptfoo_instead_of_falling_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shutil, "which", _which_node)

    with pytest.raises(RuntimeError, match="Promptfoo is not installed"):
        PromptfooLocalRunner().run(tmp_path / "results.json", tmp_path)


def test_local_runner_forces_offline_no_sync_for_provider_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entrypoint = tmp_path / "node_modules" / "promptfoo" / "dist" / "src" / "entrypoint.js"
    entrypoint.parent.mkdir(parents=True)
    entrypoint.write_text("", encoding="utf-8")
    captured: dict[str, object] = {}

    def run(command: list[str], **kwargs: object) -> SimpleNamespace:
        captured["command"] = command
        captured.update(kwargs)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(shutil, "which", _which_node)
    monkeypatch.setattr("evalid.adapters.promptfoo_runner.subprocess.run", run)

    PromptfooLocalRunner().run(Path("evals/runs/latest.json"), tmp_path)

    environment = captured["env"]
    assert isinstance(environment, dict)
    assert environment["UV_OFFLINE"] == "1"
    assert environment["UV_NO_SYNC"] == "1"


def test_comparison_service_uses_injected_ports() -> None:
    calls: list[str] = []
    expected = object()

    class Reader:
        def read(self, source: Path) -> EvaluationRun:
            calls.append(source.name)
            return EvaluationRun(source.stem, None, ())

    class Analyzer:
        def compare(
            self,
            baseline: EvaluationRun,
            candidate: EvaluationRun,
            confidence_level: float,
            bootstrap_iterations: int,
            seed: int,
            margin: float | None,
            repeated: bool,
        ) -> ComparisonResult:
            calls.append(f"{baseline.label}:{candidate.label}:{seed}")
            return expected  # type: ignore[return-value]

    class Writer:
        def write(self, result: ComparisonResult, destination: Path) -> None:
            calls.append(f"write:{destination.name}")

    service = ComparisonService(Reader(), Analyzer(), Writer())
    result = service.compare(Path("baseline.json"), Path("candidate.json"), seed=17)
    service.write_report(result, Path("result.md"))

    assert result is expected
    assert calls == [
        "baseline.json",
        "candidate.json",
        "baseline:candidate:17",
        "write:result.md",
    ]


def _which_missing(_: str) -> None:
    return None


def _which_node(_: str) -> str:
    return "node.exe"
