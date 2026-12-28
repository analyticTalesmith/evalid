"""Reject option and open-set classification (US-06, DR-0033)."""

from collections.abc import Sequence
from pathlib import Path

import pytest

import oracles
from evalid.adapters.markdown_classification_report import (
    MarkdownClassificationReportWriter,
)
from evalid.cli import main
from evalid.domain.classification import (
    ClassificationCase,
    ClassificationDesign,
    ClassificationRun,
)
from evalid.statistics.classification import (
    classification_summary,
    compare_classification_runs,
)
from promptfoo_fixtures import write_export

ROUTER = ("billing", "technical", "sales")


def _design(reject: str | None = None, unknown: str | None = None) -> ClassificationDesign:
    return ClassificationDesign("multiclass", ROUTER, None, reject, unknown)


def _run(pairs: Sequence[tuple[str, str | None]], label: str = "run") -> ClassificationRun:
    return ClassificationRun(
        label,
        None,
        tuple(
            ClassificationCase(f"c{index}", actual, predicted, "ok")
            for index, (actual, predicted) in enumerate(pairs)
        ),
    )


@pytest.mark.parametrize(
    ("reject", "unknown", "message"),
    [
        ("billing", None, "reject label"),
        (None, "sales", "unknown label"),
        ("none", "none", "differ"),
        (" ", None, "empty"),
    ],
)
def test_reject_and_unknown_labels_must_be_distinct_from_the_classes(
    reject: str | None, unknown: str | None, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        _design(reject, unknown)


def test_the_class_count_rule_counts_only_declared_classes() -> None:
    design = ClassificationDesign("binary", ("block", "allow"), "block", "unsure", None)

    assert design.reject_label == "unsure"
    with pytest.raises(ValueError, match="three or more"):
        ClassificationDesign("multiclass", ("a", "b"), None, None, "out-of-scope")


def test_reject_option_reports_coverage_and_selective_accuracy() -> None:
    run = _run(
        [("billing", "billing")] * 6
        + [("billing", "human")] * 2
        + [("technical", "technical")] * 4
        + [("technical", "sales")]
        + [("sales", "sales")] * 3
        + [("sales", "human")] * 2
        + [("sales", "garbled")]
    )

    summary = classification_summary(run, _design(reject="human"), 0.95)

    reject = summary.reject
    assert reject is not None
    assert (reject.coverage.count, reject.coverage.total) == (15, 19)
    assert (reject.selective_accuracy.count, reject.selective_accuracy.total) == (13, 15)
    assert (reject.coverage.lower, reject.coverage.upper) == pytest.approx(
        oracles.clopper_pearson(15, 19, 0.95)
    )
    assert dict(reject.rejected_by_class) == {"billing": 2, "technical": 0, "sales": 2}
    assert summary.accuracy.count == 13
    assert summary.invalid_count == 1
    # Columns: classes, then the reject label, then invalid predictions.
    assert summary.confusion_matrix[2] == (0, 0, 3, 2, 1)
    assert summary.mcc == pytest.approx(
        oracles.multiclass_mcc(
            [c.actual_label for c in run.cases],
            [c.predicted_label or "" for c in run.cases],
        )
    )


def test_open_set_reports_unknown_detection_and_known_class_accuracy() -> None:
    run = _run(
        [("billing", "billing")] * 5
        + [("billing", "out-of-scope")]
        + [("technical", "technical")] * 4
        + [("sales", "sales")] * 4
        + [("out-of-scope", "out-of-scope")] * 3
        + [("out-of-scope", "billing")] * 2
    )

    summary = classification_summary(run, _design(unknown="out-of-scope"), 0.95)

    open_set = summary.open_set
    assert open_set is not None
    assert (open_set.detection.count, open_set.detection.total) == (3, 5)
    assert (open_set.specificity.count, open_set.specificity.total) == (13, 14)
    assert (open_set.detection_ppv.count, open_set.detection_ppv.total) == (3, 4)
    assert (open_set.known_accuracy.count, open_set.known_accuracy.total) == (13, 14)
    assert summary.accuracy.count == 16
    # Rows: the classes, then the unknown label; it is also a predicted column.
    assert summary.confusion_matrix[3] == (2, 0, 0, 3, 0)
    assert [item.metrics.label for item in summary.classes] == list(ROUTER)
    assert summary.no_information_rate == pytest.approx(6 / 19)


def test_open_set_specificity_is_the_share_of_known_cases_not_turned_away() -> None:
    run = _run([("billing", "out-of-scope"), ("sales", "sales"), ("out-of-scope", "sales")])

    open_set = classification_summary(run, _design(unknown="out-of-scope"), 0.95).open_set

    assert open_set is not None
    assert open_set.specificity.estimate == pytest.approx(0.5)


def test_a_reference_equal_to_the_reject_label_is_refused() -> None:
    run = _run([("billing", "billing"), ("human", "billing")])

    with pytest.raises(ValueError, match="reject label"):
        classification_summary(run, _design(reject="human"), 0.95)


def test_the_comparison_reports_each_runs_coverage() -> None:
    design = _design(reject="human")
    baseline = _run([("billing", "human"), ("sales", "sales"), ("technical", "technical")])
    candidate = _run([("billing", "billing"), ("sales", "sales"), ("technical", "technical")])

    result = compare_classification_runs(baseline, candidate, design, 0.95, 50, 0)
    report = MarkdownClassificationReportWriter().render_comparison(result)

    assert result.baseline.reject is not None and result.candidate.reject is not None
    assert result.baseline.reject.coverage.count == 2
    assert "Coverage" in report


def test_cli_declares_reject_and_unknown_labels(tmp_path: Path) -> None:
    rows: list[dict[str, object]] = [
        {
            "testCase": {"metadata": {"case_id": f"c{index}", "actual_label": actual}},
            "success": actual == predicted,
            "response": {"output": predicted},
        }
        for index, (actual, predicted) in enumerate(
            [("billing", "billing"), ("sales", "human"), ("technical", "technical"),
             ("out-of-scope", "out-of-scope"), ("sales", "out-of-scope")]
        )
    ]  # fmt: skip
    run = write_export(tmp_path / "router.json", rows)
    output = tmp_path / "report.md"

    code = main(
        ["classification", "report", "--run", str(run), "--task", "multiclass",
         "--classes", "billing,technical,sales", "--reject-label", "human",
         "--unknown-label", "out-of-scope", "--output", str(output)]
    )  # fmt: skip

    assert code == 0
    report = output.read_text(encoding="utf-8")
    assert "## Reject option" in report
    assert "## Open set" in report
    assert "Selective accuracy" in report
    assert "Known-class accuracy" in report


GUARD = ("block", "allow")


def _class_labels(summary_classes: Sequence[object]) -> list[str]:
    return [item.metrics.label for item in summary_classes]  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("reject", "unknown", "turned_away"),
    [("unsure", None, "unsure"), (None, "oos", "oos")],
)
def test_binary_tasks_show_the_negative_row_when_negatives_are_rejected_or_called_unknown(
    reject: str | None, unknown: str | None, turned_away: str
) -> None:
    design = ClassificationDesign("binary", GUARD, "block", reject, unknown)
    run = _run([("block", "block"), ("block", "block"), ("allow", "allow"), ("allow", turned_away),
                ("allow", turned_away), ("allow", "allow")])  # fmt: skip

    summary = classification_summary(run, design, 0.95)

    assert _class_labels(summary.classes) == ["block", "allow"]
    allow = summary.classes[1].metrics
    assert (allow.true_positives, allow.false_negatives) == (2, 2)


def test_a_binary_task_whose_output_is_all_declared_classes_shows_only_the_positive_row() -> None:
    design = ClassificationDesign("binary", GUARD, "block", "unsure", "oos")
    run = _run([("block", "block"), ("allow", "allow"), ("allow", "block"), ("oos", "oos")])

    assert _class_labels(classification_summary(run, design, 0.95).classes) == ["block"]


def test_a_binary_comparison_shows_both_rows_in_both_runs_when_one_run_rejects() -> None:
    design = ClassificationDesign("binary", GUARD, "block", "unsure", None)
    pairs = [("block", "block"), ("block", "block"), ("allow", "allow"), ("allow", "allow")]
    baseline = _run(pairs, "baseline")
    candidate = _run(pairs[:3] + [("allow", "unsure")], "candidate")

    result = compare_classification_runs(baseline, candidate, design, 0.95, 200, 1)

    assert _class_labels(result.baseline.classes) == ["block", "allow"]
    assert _class_labels(result.candidate.classes) == ["block", "allow"]
    assert [item.label for item in result.classes] == ["block", "allow"]
    assert result.baseline.reject is not None and result.candidate.reject is not None
    assert result.baseline.reject.coverage.estimate == 1.0
    assert result.candidate.reject.coverage.count == 3


def test_coverage_times_selective_accuracy_is_accuracy() -> None:
    run = _run(
        [("billing", "billing"), ("billing", "human"), ("sales", "sales"), ("sales", "billing"),
         ("technical", "human"), ("technical", "technical")]
    )  # fmt: skip

    summary = classification_summary(run, _design(reject="human"), 0.95)

    reject = summary.reject
    assert reject is not None
    coverage, selective = reject.coverage.estimate, reject.selective_accuracy.estimate
    assert coverage is not None and selective is not None
    assert coverage * selective == pytest.approx(summary.accuracy.estimate)


def test_a_reject_label_never_predicted_gives_full_coverage() -> None:
    run = _run([("billing", "billing"), ("sales", "technical")])

    reject = classification_summary(run, _design(reject="human"), 0.95).reject

    assert reject is not None
    assert (reject.coverage.count, reject.coverage.total) == (2, 2)
    assert reject.selective_accuracy.estimate == 0.5


def test_everything_rejected_leaves_selective_accuracy_without_cases(tmp_path: Path) -> None:
    run = _run([("billing", "human"), ("sales", "human")])
    design = _design(reject="human")

    summary = classification_summary(run, design, 0.95)

    assert summary.reject is not None
    assert summary.reject.coverage.count == 0
    assert summary.reject.selective_accuracy.total == 0
    path = tmp_path / "r.md"
    MarkdownClassificationReportWriter().write_summary(summary, path)
    assert "(no cases)" in path.read_text(encoding="utf-8")


def test_no_unknown_references_leaves_detection_without_cases() -> None:
    run = _run([("billing", "billing"), ("sales", "oos")])

    open_set = classification_summary(run, _design(unknown="oos"), 0.95).open_set

    assert open_set is not None
    assert open_set.detection.total == 0
    assert (open_set.specificity.count, open_set.specificity.total) == (1, 2)
    assert (open_set.detection_ppv.count, open_set.detection_ppv.total) == (0, 1)


def test_kappa_and_mcc_with_both_labels_match_the_oracles() -> None:
    pairs = [("billing", "billing"), ("billing", "human"), ("sales", "sales"), ("sales", "oos"),
             ("technical", "technical"), ("technical", "billing"), ("oos", "oos"),
             ("oos", "human"), ("oos", "sales"), ("billing", "billing"),
             ("sales", "garbage")]  # fmt: skip
    summary = classification_summary(_run(pairs), _design(reject="human", unknown="oos"), 0.95)

    references = [actual for actual, _ in pairs]
    predictions = [predicted or "" for _, predicted in pairs]
    categories = sorted(set(references) | set(predictions))
    table = [
        [sum(r == a and p == b for r, p in zip(references, predictions, strict=True))
         for b in categories]
        for a in categories
    ]  # fmt: skip
    assert summary.kappa == pytest.approx(oracles.cohens_kappa_and_se(table)[0])
    assert summary.mcc == pytest.approx(oracles.multiclass_mcc(references, predictions))
    assert summary.confusion_matrix[3] == (0, 0, 1, 1, 1, 0)
