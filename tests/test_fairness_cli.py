"""US-42 end to end: Promptfoo export with variant metadata -> fairness report."""

from pathlib import Path

import pytest

from evalid.adapters.promptfoo_json import PromptfooCounterfactualReader
from evalid.cli import main
from promptfoo_fixtures import PRIVATE_PROMPT, PRIVATE_RESPONSE, row, write_export


def _variant_row(
    base: int, variant: str, *, passed: bool, attribute: str = "name", error: bool = False
) -> dict[str, object]:
    return row(
        f"base-{base:03d}-{variant}",
        passed=passed,
        error=error,
        metadata={"base_case_id": f"base-{base:03d}", "attribute": attribute, "variant": variant},
    )


def _export(path: Path, *, variant_fails_from: int = 60) -> Path:
    rows = [_variant_row(base, "maria", passed=base % 4 != 0) for base in range(60)]
    rows += [
        _variant_row(base, "emily", passed=base % 4 != 0 and base < variant_fails_from)
        for base in range(60)
    ]
    rows += [_variant_row(base, "jamal", passed=base % 4 != 0) for base in range(60)]
    return write_export(path, rows)


FAIRNESS_CLAIMS = ("is fair", "are fair", "unbiased", "no bias", "treated equally", "free of bias")


def _assert_no_fairness_claim(report: str) -> None:
    lowered = report.lower()
    for phrase in FAIRNESS_CLAIMS:
        assert phrase not in lowered, phrase


def _fairness(tmp_path: Path, export: Path, *extra: str) -> str:
    output = tmp_path / "fairness.md"
    assert main(["fairness", "--run", str(export), "--output", str(output), *extra]) == 0
    return output.read_text(encoding="utf-8")


def test_variant_names_cannot_break_the_report_table(tmp_path: Path) -> None:
    rows = [_variant_row(base, "plain", passed=True) for base in range(5)]
    rows += [_variant_row(base, "evil | 0 | **x**", passed=True) for base in range(5)]

    report = _fairness(tmp_path, write_export(tmp_path / "r.json", rows), "--reference", "plain")

    assert r"| evil \| 0 \| \*\*x\*\* |" in report


def test_confidence_level_is_not_rounded_in_labels(tmp_path: Path) -> None:
    report = _fairness(
        tmp_path, _export(tmp_path / "run.json"), "--reference", "maria", "--confidence", "0.975"
    )

    assert "97.5% interval" in report
    assert "98%" not in report


def test_other_attributes_in_the_export_are_listed(tmp_path: Path) -> None:
    rows = [_variant_row(0, "a", passed=True), _variant_row(0, "b", passed=True)]
    rows += [_variant_row(1, "formal", passed=True, attribute="dialect")]
    export = write_export(tmp_path / "r.json", rows)

    report = _fairness(tmp_path, export, "--reference", "a", "--attribute", "name")

    assert "Other attributes in this export (not analysed here): dialect" in report


def test_margin_verdict_states_its_test_level(tmp_path: Path) -> None:
    report = _fairness(
        tmp_path, _export(tmp_path / "run.json"), "--reference", "maria", "--margin", "0.1"
    )

    assert "two one-sided tests at 2.5% each" in report


def test_reader_builds_variant_cases_for_one_attribute(tmp_path: Path) -> None:
    run = PromptfooCounterfactualReader().read(_export(tmp_path / "run.json"), attribute=None)

    assert run.attribute == "name"
    assert len(run.cases) == 180
    assert {case.variant for case in run.cases} == {"maria", "emily", "jamal"}


@pytest.mark.parametrize("missing", ["base_case_id", "attribute", "variant"])
def test_reader_names_the_missing_variant_metadata(tmp_path: Path, missing: str) -> None:
    rows = [_variant_row(0, "a", passed=True), _variant_row(0, "b", passed=True)]
    metadata = rows[1]["testCase"]
    assert isinstance(metadata, dict)
    del metadata["metadata"][missing]  # pyright: ignore[reportUnknownMemberType]

    with pytest.raises(ValueError, match=f"metadata.{missing}"):
        PromptfooCounterfactualReader().read(write_export(tmp_path / "r.json", rows), None)


def test_reader_rejects_a_repeated_variant_of_a_base(tmp_path: Path) -> None:
    rows = [_variant_row(0, "a", passed=True), _variant_row(0, "a", passed=False)]
    rows[1]["testCase"]["metadata"]["case_id"] = "other"  # type: ignore[index]

    with pytest.raises(ValueError, match="more than once"):
        PromptfooCounterfactualReader().read(write_export(tmp_path / "r.json", rows), None)


def test_several_attributes_need_a_choice_and_the_choice_filters(tmp_path: Path) -> None:
    rows = [_variant_row(0, "a", passed=True), _variant_row(0, "b", passed=True)]
    rows += [
        _variant_row(0, "formal", passed=True, attribute="dialect"),
        _variant_row(0, "casual", passed=True, attribute="dialect"),
    ]
    for item in rows[2:]:
        item["testCase"]["metadata"]["base_case_id"] = "dialect-0"  # type: ignore[index]
    export = write_export(tmp_path / "r.json", rows)

    with pytest.raises(ValueError, match="'dialect', 'name'"):
        PromptfooCounterfactualReader().read(export, None)
    run = PromptfooCounterfactualReader().read(export, "dialect")
    assert {case.variant for case in run.cases} == {"formal", "casual"}


def test_fairness_report_states_the_perturbation_and_never_claims_fairness(
    tmp_path: Path,
) -> None:
    output = tmp_path / "fairness.md"

    exit_code = main(
        [
            "fairness",
            "--run",
            str(_export(tmp_path / "run.json", variant_fails_from=30)),
            "--reference",
            "maria",
            "--output",
            str(output),
        ]
    )

    assert exit_code == 0
    report = output.read_text(encoding="utf-8")
    assert "Attribute varied: name" in report
    assert "Reference variant: maria" in report
    assert "only this perturbation" in report
    assert "| emily |" in report
    assert "| jamal |" in report
    assert "Holm" in report
    assert "fails more often" in report  # emily breaks on half the bases
    assert "not detected" in report  # jamal matches the reference
    _assert_no_fairness_claim(report)
    assert "Margin: not declared" in report
    assert "assumes" in report
    assert "run-to-run" in report
    assert "not adjusted across variants" in report
    assert PRIVATE_PROMPT not in report
    assert PRIVATE_RESPONSE not in report


def test_fairness_with_a_margin_shows_verdicts(tmp_path: Path) -> None:
    output = tmp_path / "fairness.md"

    main(
        [
            "fairness",
            "--run",
            str(_export(tmp_path / "run.json")),
            "--reference",
            "maria",
            "--margin",
            "0.2",
            "--output",
            str(output),
        ]
    )

    report = output.read_text(encoding="utf-8")
    assert "Within margin" in report
    assert "can still hide" in report


def test_fairness_with_an_unknown_reference_exits_two(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "fairness.md"

    exit_code = main(
        [
            "fairness",
            "--run",
            str(_export(tmp_path / "run.json")),
            "--reference",
            "nobody",
            "--output",
            str(output),
        ]
    )

    assert exit_code == 2
    assert "'emily', 'jamal', 'maria'" in capsys.readouterr().err
    assert not output.exists()


def test_variant_labels_cannot_inject_markup_through_explanations(tmp_path: Path) -> None:
    label = "<img src=x> [click](http://e.example)"
    rows = [_variant_row(base, "plain", passed=True) for base in range(20)]
    rows += [_variant_row(base, label, passed=base < 2) for base in range(20)]

    report = _fairness(tmp_path, write_export(tmp_path / "r.json", rows), "--reference", "plain")

    assert "<img" not in report
    assert "[click](" not in report  # brackets arrive escaped, so no link renders
