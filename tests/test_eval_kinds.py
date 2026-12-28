"""US-19: six evaluation kinds, each recording its evidence, unit, aggregation and assumptions."""

from pathlib import Path

import pytest

from evalid.adapters.promptfoo_json import PromptfooKindReader
from evalid.cli import main
from evalid.domain.eval_kinds import (
    EVAL_KIND_CATALOG,
    KindDeclaration,
    check_declarations,
)
from promptfoo_fixtures import PRIVATE_PROMPT, row, write_export
from workflow_yaml import load_workflow, mapping, sequence

TEMPLATES = Path(__file__).parents[1] / "evals" / "templates"
VALID: dict[str, dict[str, object]] = {
    "exact": {},
    "constraint": {"constraint": "no-cacao"},
    "threshold": {"threshold": 0.8, "unit": "readability score"},
    "construct": {"construct": "clarity", "operationalization": "Flesch reading ease"},
    "rubric": {"rubric": "tone-v1", "deterministic_gap": "Tone cannot be string-matched."},
    "pairwise": {"comparison": "more helpful answer", "deterministic_gap": "A reader judgment."},
}


def _declaration(
    case_id: str,
    kind: object,
    fields: dict[str, object] | None = None,
    asserts: tuple[str, ...] = (),
) -> KindDeclaration:
    fields = fields or {}
    return KindDeclaration(
        case_id=case_id, kind=kind, fields=tuple(fields.items()), assertion_types=asserts
    )


def test_catalog_has_the_six_kinds_with_every_record() -> None:
    assert [spec.kind for spec in EVAL_KIND_CATALOG] == list(VALID)
    for spec in EVAL_KIND_CATALOG:
        for text in (
            spec.claim,
            spec.reference_evidence,
            spec.unit,
            spec.aggregation,
            spec.assumptions,
            spec.analysis,
        ):
            assert text.strip()


@pytest.mark.parametrize("kind", list(VALID))
def test_a_complete_declaration_passes(kind: str) -> None:
    result = check_declarations((_declaration("a", kind, VALID[kind]),))

    assert result.problems == ()
    assert result.counts == ((kind, 1),)


@pytest.mark.parametrize(
    ("kind", "fields", "message"),
    [
        (None, {}, "no metadata.eval_kind"),
        ("judgement", {}, "must be one of"),
        (5, {}, "found a int"),
        ("   ", {}, "found blank text"),
        ("constraint", {}, "needs metadata.constraint"),
        ("threshold", {"unit": "points"}, "needs metadata.threshold"),
        ("threshold", {"threshold": "high", "unit": "points"}, "must be a finite number"),
        ("threshold", {"threshold": True, "unit": "points"}, "must be a finite number"),
        ("threshold", {"threshold": float("inf"), "unit": "points"}, "must be a finite number"),
        ("threshold", {"threshold": float("nan"), "unit": "points"}, "must be a finite number"),
        ("threshold", {"threshold": 10**400, "unit": "points"}, "must be a finite number"),
        ("threshold", {"threshold": 0.5}, "needs metadata.unit"),
        ("construct", {"construct": "clarity"}, "needs metadata.operationalization"),
        ("rubric", {"rubric": "tone-v1"}, "needs metadata.deterministic_gap"),
        ("rubric", {"rubric": "tone-v1", "deterministic_gap": "   "}, "deterministic_gap"),
        ("pairwise", {"comparison": 3, "deterministic_gap": "x"}, "needs metadata.comparison"),
        ("pairwise", {"comparison": "clearer"}, "needs metadata.deterministic_gap"),
    ],
)
def test_incomplete_declarations_are_reported(
    kind: object, fields: dict[str, object], message: str
) -> None:
    result = check_declarations((_declaration("case-1", kind, fields),))

    assert len(result.problems) == 1
    assert "case-1" in result.problems[0]
    assert message in result.problems[0]


def test_every_problem_is_reported_at_once() -> None:
    result = check_declarations(
        (
            _declaration("a", None),
            _declaration("b", "rubric", {"rubric": "tone-v1"}),
            _declaration("c", "exact"),
        )
    )

    assert len(result.problems) == 2
    assert result.counts == (("exact", 1), ("rubric", 1))


def test_mixed_kinds_are_flagged_for_separate_analysis() -> None:
    result = check_declarations(
        (_declaration("a", "exact"), _declaration("b", "pairwise", {"comparison": "x"}))
    )

    assert result.mixed


def _row(case_id: str, **metadata: object) -> dict[str, object]:
    return row(case_id, passed=True, metadata=metadata)


def test_reader_keeps_only_kind_fields(tmp_path: Path) -> None:
    export = write_export(
        tmp_path / "r.json",
        [
            _row(
                "a",
                eval_kind="rubric",
                rubric="tone-v1",
                deterministic_gap="tone",
                notes="SECRET_9",
            )
        ],
    )

    (declaration,) = PromptfooKindReader().read(export)

    assert declaration.kind == "rubric"
    assert dict(declaration.fields) == {"rubric": "tone-v1", "deterministic_gap": "tone"}
    assert "SECRET_9" not in repr(declaration)


def test_kinds_check_passes_and_names_the_analysis(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    export = write_export(
        tmp_path / "r.json",
        [
            _row("a", eval_kind="exact"),
            _row("b", eval_kind="constraint", constraint="no-cacao"),
        ],
    )

    assert main(["kinds", "check", "--run", str(export)]) == 0
    out = capsys.readouterr().out
    assert "exact: 1 case" in out
    assert "constraint: 1 case" in out
    assert "analyze each kind separately" in out
    assert PRIVATE_PROMPT not in out


def test_kinds_check_lists_problems_and_exits_two(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    export = write_export(
        tmp_path / "r.json", [_row("a"), _row("b", eval_kind="rubric", rubric="tone-v1")]
    )

    assert main(["kinds", "check", "--run", str(export)]) == 2
    err = capsys.readouterr().err
    assert "no metadata.eval_kind" in err
    assert "needs metadata.deterministic_gap" in err


def test_kinds_list_prints_the_catalog(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["kinds", "list"]) == 0
    out = capsys.readouterr().out
    for kind in VALID:
        assert f"## {kind}" in out
    assert "Reference evidence" in out


def _template_export(path: Path, tmp_path: Path) -> Path:
    """Turn a template's tests into export rows, so they go through the real reader."""
    rows: list[dict[str, object]] = []
    for test in sequence(load_workflow(path)["tests"]):
        case = mapping(test)
        metadata = mapping(case["metadata"])
        result = row(str(metadata["case_id"]), passed=True, metadata=metadata)
        test_case = mapping(result["testCase"])
        test_case["assert"] = case.get("assert", [])
        result["testCase"] = test_case
        rows.append(result)
    return write_export(tmp_path / f"{path.stem}.json", rows)


@pytest.mark.parametrize("kind", list(VALID))
def test_each_template_declares_a_valid_kind(kind: str, tmp_path: Path) -> None:
    export = _template_export(TEMPLATES / f"{kind}.yaml", tmp_path)

    result = check_declarations(PromptfooKindReader().read(export))

    assert result.problems == ()
    assert result.counts == ((kind, 1),)


def test_the_starter_suite_declares_valid_kinds(tmp_path: Path) -> None:
    export = _template_export(TEMPLATES.parent / "promptfooconfig.yaml", tmp_path)

    assert check_declarations(PromptfooKindReader().read(export)).problems == ()


@pytest.mark.parametrize("assertion", ["llm-rubric", "not-llm-rubric", "model-graded-closedqa"])
def test_a_judge_outside_rubric_or_pairwise_is_refused(assertion: str) -> None:
    result = check_declarations(
        (_declaration("a", "construct", VALID["construct"], asserts=(assertion,)),)
    )

    assert len(result.problems) == 1
    assert "model-graded assertion" in result.problems[0]


def test_a_judge_in_a_rubric_case_is_allowed() -> None:
    result = check_declarations(
        (_declaration("a", "rubric", VALID["rubric"], asserts=("llm-rubric",)),)
    )

    assert result.problems == ()


def test_identical_repeats_count_once_and_conflicts_are_reported() -> None:
    same = _declaration("a", "exact")
    conflict = _declaration("b", "rubric", VALID["rubric"])

    result = check_declarations((same, same, conflict, _declaration("b", "exact")))

    assert result.counts == (("exact", 1), ("rubric", 1))
    assert len(result.problems) == 1
    assert "'b' appears more than once" in result.problems[0]


def test_reader_keeps_only_the_declared_kinds_fields(tmp_path: Path) -> None:
    export = write_export(
        tmp_path / "r.json",
        [_row("a", eval_kind="exact", unit="SECRET_UNIT", comparison="SECRET_CMP")],
    )

    (declaration,) = PromptfooKindReader().read(export)

    assert declaration.fields == ()
    assert "SECRET" not in repr(declaration)


def test_threshold_template_states_its_cut_off_once() -> None:
    text = (TEMPLATES / "threshold.yaml").read_text(encoding="utf-8")

    assert "context.test.metadata.threshold" in text
    assert "<= 12" not in text
