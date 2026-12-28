"""US-43 end to end: Promptfoo export with a subgroup metadata key -> disparity report."""

from pathlib import Path

import pytest

from evalid.adapters.promptfoo_json import PromptfooSubgroupReader
from evalid.cli import main
from promptfoo_fixtures import PRIVATE_PROMPT, PRIVATE_RESPONSE, row, write_export

FAIRNESS_CLAIMS = ("is fair", "are fair", "unbiased", "no bias", "free of bias", "treated equally")
NEGATED = "not evidence of no disparity"


def _export(path: Path) -> Path:
    rows: list[dict[str, object]] = []
    groups = (("north", 80, 100), ("south", 25, 50), ("west", 7, 9), ("east", 190, 200))
    for name, passes, total in groups:
        rows += [
            row(f"{name}-{index}", passed=index < passes, metadata={"region": name})
            for index in range(total)
        ]
    rows.append(row("unlabelled-0", passed=True))
    return write_export(path, rows)


def test_reader_reads_the_named_metadata_key(tmp_path: Path) -> None:
    run = PromptfooSubgroupReader().read(_export(tmp_path / "r.json"), "region")

    assert run.attribute == "region"
    assert {case.subgroup for case in run.cases} == {"north", "south", "west", "east", None}


@pytest.mark.parametrize("reserved", ["case_id", "tags", "variant", "actual_label"])
def test_reserved_keys_cannot_be_subgroup_attributes(tmp_path: Path, reserved: str) -> None:
    with pytest.raises(ValueError, match="reserved"):
        PromptfooSubgroupReader().read(_export(tmp_path / "r.json"), reserved)


def test_an_attribute_no_case_carries_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="No case has metadata.dialect"):
        PromptfooSubgroupReader().read(_export(tmp_path / "r.json"), "dialect")


def test_non_text_subgroup_values_are_rejected(tmp_path: Path) -> None:
    rows = [row("a", passed=True, metadata={"region": 3})]

    with pytest.raises(ValueError, match="metadata.region"):
        PromptfooSubgroupReader().read(write_export(tmp_path / "r.json", rows), "region")


def test_repeated_case_ids_are_rejected(tmp_path: Path) -> None:
    rows = [row("a", passed=True, metadata={"region": "n"}) for _ in range(2)]

    with pytest.raises(ValueError, match="more than once"):
        PromptfooSubgroupReader().read(write_export(tmp_path / "r.json", rows), "region")


def test_disparity_report(tmp_path: Path) -> None:
    output = tmp_path / "disparity.md"

    exit_code = main(
        [
            "disparity",
            "--run",
            str(_export(tmp_path / "r.json")),
            "--attribute",
            "region",
            "--reference",
            "north",
            "--output",
            str(output),
        ]
    )

    assert exit_code == 0
    report = output.read_text(encoding="utf-8")
    assert "Attribute: region" in report
    assert "Reference group: north" in report
    assert "| south |" in report
    assert "| west |" in report
    assert "Below four-fifths" in report
    assert "Under-powered" in report
    assert "Cleared by screen" in report
    assert "Holm" in report
    assert "screening heuristic, not a legal or statistical determination" in report
    assert "not adjusted across subgroups" in report
    assert "1 case without a region label" in report
    lowered = report.lower()
    assert "no disparity" not in lowered.replace(NEGATED, "")
    for phrase in FAIRNESS_CLAIMS:
        assert phrase not in lowered, phrase
    assert PRIVATE_PROMPT not in report
    assert PRIVATE_RESPONSE not in report


def test_disparity_with_an_unknown_reference_exits_two(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "disparity.md"

    exit_code = main(
        [
            "disparity",
            "--run",
            str(_export(tmp_path / "r.json")),
            "--attribute",
            "region",
            "--reference",
            "nowhere",
            "--output",
            str(output),
        ]
    )

    assert exit_code == 2
    assert "'east', 'north', 'south', 'west'" in capsys.readouterr().err
    assert not output.exists()


def test_labels_cannot_inject_markup_through_explanations(tmp_path: Path) -> None:
    label = "<img src=x onerror=alert(1)> [click](http://e.example)"
    rows = [row(f"a-{i}", passed=i < 8, metadata={"region": "ref"}) for i in range(10)]
    rows += [row(f"b-{i}", passed=i < 1, metadata={"region": label}) for i in range(10)]
    output = tmp_path / "disparity.md"

    main(
        [
            "disparity",
            "--run",
            str(write_export(tmp_path / "r.json", rows)),
            "--attribute",
            "region",
            "--reference",
            "ref",
            "--output",
            str(output),
        ]
    )

    report = output.read_text(encoding="utf-8")
    assert "<img" not in report
    assert "[click](" not in report  # brackets arrive escaped, so no link renders
