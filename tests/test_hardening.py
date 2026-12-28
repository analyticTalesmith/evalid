"""Trust boundaries for a local release (DR-0038): input files cannot choose where the platform
writes, add structure to a report, overwrite an input, or receive the caller's secrets."""

import csv
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from evalid.adapters.labelling_api import create_labelling_app
from evalid.adapters.labelling_csv import CsvRatingsStore
from evalid.adapters.markdown_text import escape_cell
from evalid.adapters.promptfoo_runner import PromptfooLocalRunner, child_environment
from evalid.application.labelling import LabellingService
from evalid.cli import main
from evalid.domain.labelling import LabelCase, LabellingSetup
from promptfoo_fixtures import outcome_rows, row, write_export

ROOT = Path(__file__).parents[1]
# One line, under 128 characters, no comma: valid as a label everywhere, hostile as Markdown.
HOSTILE = (
    "x](javascript:alert(1)) <img src=y> ![p](https://e.example/t.png) *b* "
    "x_www.e.example a@e.example"
)


def assert_inert(report: str) -> None:
    """The hostile value appears only as text: no link, image, HTML or autolink."""
    assert "<img" not in report
    assert "![" not in report
    assert not re.search(r"(?<!\\)\]\(javascript", report)
    assert "https://e.example" not in report
    assert "www.e.example" not in report
    assert "a@e.example" not in report


@pytest.fixture(autouse=True)
def _no_github_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


# --- Gate configs are confined to their folder ---------------------------------------------


def _gate(
    root: Path,
    *,
    report: str = "out/r.md",
    summary: str = "out/s.json",
    name: str = "consumer",
    baseline: str = "evals/b.json",
) -> Path:
    (root / "evals").mkdir(parents=True, exist_ok=True)
    write_export(root / "evals" / "b.json", outcome_rows([True] * 200))
    write_export(root / "evals" / "c.json", outcome_rows([True] * 200))
    config = root / "eval-gate.toml"
    config.write_text(
        f"name = {json.dumps(name)}\n[gate]\nbaseline = {json.dumps(baseline)}\n"
        f'candidate = "evals/c.json"\nreport = {json.dumps(report)}\n'
        f"summary = {json.dumps(summary)}\nmargin = 0.05\nbootstrap_iterations = 100\n",
        encoding="utf-8",
    )
    return config


@pytest.mark.parametrize(
    ("report", "summary", "message"),
    [
        ("../escaped/r.md", "out/s.json", "must stay inside"),
        ("out/r.md", "ABSOLUTE", "must be a relative path"),
        ("out/run.bat", "out/s.json", ".md"),
        ("out/r.md", "out/s.md", ".json"),
    ],
)
def test_gate_outputs_must_stay_in_the_config_folder_with_safe_suffixes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], report: str, summary: str, message: str
) -> None:
    consumer = tmp_path / "consumer"
    outside = tmp_path / "outside" / "s.json"
    config = _gate(consumer, report=report, summary=summary.replace("ABSOLUTE", outside.as_posix()))

    assert main(["gate", "--config", str(config)]) == 2
    assert message in capsys.readouterr().err
    assert not (tmp_path / "escaped").exists() and not outside.exists()
    assert not (consumer / "out").exists()


def test_gate_paths_may_reach_the_enclosing_repository_but_not_beyond(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    write_export(repo / "elsewhere.json", outcome_rows([True] * 200))
    config = _gate(repo / "gates", baseline="../elsewhere.json")
    assert main(["gate", "--config", str(config)]) == 0

    outside = _gate(repo / "gates", baseline="../../outside.json")
    write_export(tmp_path / "outside.json", outcome_rows([True] * 200))
    assert main(["gate", "--config", str(outside)]) == 2
    assert "must stay inside" in capsys.readouterr().err


def test_gate_inputs_must_stay_in_the_config_folder(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _gate(tmp_path / "consumer", baseline="../elsewhere.json")
    write_export(tmp_path / "elsewhere.json", outcome_rows([True] * 200))

    assert main(["gate", "--config", str(config)]) == 2
    assert "must stay inside" in capsys.readouterr().err


def test_gate_refuses_a_symlinked_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    consumer = tmp_path / "consumer"
    config = _gate(consumer)
    target = tmp_path / "victim.md"
    target.write_text("keep me", encoding="utf-8")
    (consumer / "out").mkdir()
    try:
        (consumer / "out" / "r.md").symlink_to(target)
    except OSError:
        pytest.skip("Creating symlinks needs extra rights on this system.")

    assert main(["gate", "--config", str(config)]) == 2
    assert target.read_text(encoding="utf-8") == "keep me"


def test_gate_escapes_the_consumer_name_everywhere(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    step_summary = tmp_path / "step.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(step_summary))
    consumer = tmp_path / "consumer"
    config = _gate(consumer, name=HOSTILE)

    assert main(["gate", "--config", str(config)]) == 0
    assert_inert((consumer / "out" / "r.md").read_text(encoding="utf-8"))
    assert_inert(step_summary.read_text(encoding="utf-8"))


# --- Every string from an input file is escaped in reports ----------------------------------


def test_escape_cell_breaks_autolinks_and_markup() -> None:
    escaped = escape_cell(HOSTILE)
    assert_inert(escaped)
    assert "e.example" in escaped  # still readable as text


def test_case_ids_must_be_one_short_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [
        row("ok\n# Injected heading", passed=True),
        row("b", passed=True),
        row("c", passed=True),
    ]
    base = write_export(tmp_path / "b.json", rows)
    cand = write_export(tmp_path / "c.json", rows)

    out = tmp_path / "r.md"
    assert (
        main(["compare", "--baseline", str(base), "--candidate", str(cand), "--output", str(out)])
        == 2
    )
    assert "case_id" in capsys.readouterr().err
    assert not out.exists()


def test_comparison_report_escapes_case_ids_tags_and_run_labels(tmp_path: Path) -> None:
    rows_b = [row(f"{HOSTILE}-{i}", passed=True, tags=[HOSTILE]) for i in range(12)]
    rows_c = [row(f"{HOSTILE}-{i}", passed=i % 3 != 0, tags=[HOSTILE]) for i in range(12)]
    # Run labels come from file names, which can carry Markdown too.
    base = write_export(tmp_path / "![b](x.json", rows_b)
    cand = write_export(tmp_path / "[c](javascript;y.json", rows_c)
    out = tmp_path / "r.md"

    assert (
        main(["compare", "--baseline", str(base), "--candidate", str(cand), "--output", str(out)])
        == 0
    )
    report = out.read_text(encoding="utf-8")
    assert_inert(report)
    assert "javascript" in report  # the value is shown, as text


def _classified(path: Path, pairs: list[tuple[str, str]], flip: bool = False) -> Path:
    rows: list[dict[str, object]] = []
    for index, (actual, predicted) in enumerate(pairs):
        if flip and index % 4 == 0:
            predicted = "other" if predicted == HOSTILE else HOSTILE
        item = row(f"case-{index}", passed=actual == predicted, metadata={"actual_label": actual})
        item["response"] = {"output": predicted}
        rows.append(item)
    return write_export(path, rows)


def test_classification_reports_escape_class_names(tmp_path: Path) -> None:
    pairs = [(HOSTILE, HOSTILE)] * 8 + [("other", "other")] * 8 + [(HOSTILE, "other")] * 2
    base = _classified(tmp_path / "base.json", pairs)
    cand = _classified(tmp_path / "cand.json", pairs, flip=True)
    classes = f"{HOSTILE},other"
    single, compared = tmp_path / "one.md", tmp_path / "two.md"

    assert (
        main(
            [
                "classification",
                "report",
                "--run",
                str(base),
                "--task",
                "binary",
                "--classes",
                classes,
                "--positive",
                HOSTILE,
                "--output",
                str(single),
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "classification",
                "compare",
                "--baseline",
                str(base),
                "--candidate",
                str(cand),
                "--task",
                "binary",
                "--classes",
                classes,
                "--positive",
                HOSTILE,
                "--output",
                str(compared),
            ]
        )
        == 0
    )
    assert_inert(single.read_text(encoding="utf-8"))
    assert_inert(compared.read_text(encoding="utf-8"))


def _csv(path: Path, header: list[str], rows: list[list[Any]]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    return path


def test_csv_driven_reports_escape_group_and_outcome_names(tmp_path: Path) -> None:
    outcomes = [
        [f"u{i}", HOSTILE if i < 30 else "plain", HOSTILE if i % 3 else "ok"] for i in range(60)
    ]
    data = _csv(tmp_path / "cat.csv", ["unit_id", "group", "outcome"], outcomes)
    values = [[f"u{i}", HOSTILE if i < 30 else "plain", i % 7] for i in range(60)]
    measures = _csv(tmp_path / "means.csv", ["unit_id", "group", "value"], values)
    three = [[f"u{i}", [HOSTILE, "plain", "third"][i % 3], i % 5] for i in range(60)]
    groups3 = _csv(tmp_path / "three.csv", ["unit_id", "group", "value"], three)
    cat, mean, anova = tmp_path / "cat.md", tmp_path / "means.md", tmp_path / "anova.md"

    assert (
        main(
            [
                "categorical",
                "--data",
                str(data),
                "--group",
                HOSTILE,
                "--group",
                "plain",
                "--output",
                str(cat),
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "means",
                "--data",
                str(measures),
                "--group",
                HOSTILE,
                "--group",
                "plain",
                "--design",
                "independent",
                "--metric",
                HOSTILE,
                "--output",
                str(mean),
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "anova",
                "--data",
                str(groups3),
                "--group",
                HOSTILE,
                "--group",
                "plain",
                "--group",
                "third",
                "--metric",
                HOSTILE,
                "--output",
                str(anova),
            ]
        )
        == 0
    )
    for report in (cat, mean, anova):
        assert_inert(report.read_text(encoding="utf-8"))


# --- A report never overwrites one of its inputs --------------------------------------------


def test_output_may_not_overwrite_an_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = write_export(tmp_path / "b.json", outcome_rows([True] * 10))
    cand = write_export(tmp_path / "c.json", outcome_rows([True] * 10))
    before = base.read_bytes()

    assert (
        main(
            [
                "compare",
                "--baseline",
                str(base),
                "--candidate",
                str(cand),
                "--output",
                str(tmp_path / "." / "b.json"),
            ]
        )
        == 2
    )
    assert "input" in capsys.readouterr().err
    assert base.read_bytes() == before


def test_output_may_not_be_a_symlink(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    base = write_export(tmp_path / "b.json", outcome_rows([True] * 10))
    cand = write_export(tmp_path / "c.json", outcome_rows([True] * 10))
    victim = tmp_path / "victim.txt"
    victim.write_text("keep me", encoding="utf-8")
    link = tmp_path / "r.md"
    try:
        link.symlink_to(victim)
    except OSError:
        pytest.skip("Creating symlinks needs extra rights on this system.")

    assert (
        main(["compare", "--baseline", str(base), "--candidate", str(cand), "--output", str(link)])
        == 2
    )
    assert victim.read_text(encoding="utf-8") == "keep me"


# --- Private content stays in ignored places; child processes get an allowlist --------------


def test_child_environment_passes_only_what_promptfoo_needs() -> None:
    caller = {
        "PATH": "/bin",
        "SystemRoot": "C:\\Windows",
        "TEMP": "/tmp",  # noqa: S108 - a fake environment value, nothing is written there
        "UV_INDEX_URL": "https://example.invalid/simple",
        "OPENAI_API_KEY": "sk-canary-0000",
        "ANTHROPIC_API_KEY": "canary",
        "OTEL_LOG_RAW_API_BODIES": "1",
        "PROMPTFOO_SHARE_URL": "https://example.invalid",
        "AWS_SECRET_ACCESS_KEY": "canary",
    }
    environment = child_environment(caller, ROOT)

    assert environment["PATH"] == "/bin" and environment["SystemRoot"] == "C:\\Windows"
    assert environment["UV_INDEX_URL"] == caller["UV_INDEX_URL"]
    assert environment["PROMPTFOO_DISABLE_SHARING"] == "1"
    for secret in (
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "OTEL_LOG_RAW_API_BODIES",
        "PROMPTFOO_SHARE_URL",
        "AWS_SECRET_ACCESS_KEY",
    ):
        assert secret not in environment
    assert "canary" not in json.dumps(environment)


def test_runner_keeps_results_out_of_promptfoos_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = tmp_path / "node_modules" / "promptfoo" / "dist" / "src" / "entrypoint.js"
    entry.parent.mkdir(parents=True)
    entry.write_text("", encoding="utf-8")
    seen: dict[str, Any] = {}

    def fake_run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        seen["argv"], seen["env"] = argv, kwargs["env"]
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-canary-0000")
    PromptfooLocalRunner().run(Path("out.json"), tmp_path)

    assert "--no-write" in seen["argv"]
    assert "OPENAI_API_KEY" not in seen["env"]


def test_npm_runner_script_matches_the_python_runner() -> None:
    script = (ROOT / "scripts" / "run-eval.mjs").read_text(encoding="utf-8")
    assert '"--no-write"' in script
    assert "...process.env" not in script
    assert "PROMPTFOO_DISABLE_SHARING" in script


def test_default_output_folders_are_ignored() -> None:
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    for entry in ("reports/", ".hypothesis/", "sbom-*.json"):
        assert entry in ignored


# --- Labelling tool -----------------------------------------------------------------------

SETUP = LabellingSetup(("fail", "pass"), None, "adjudicated", frozenset(), 7)


@pytest.mark.parametrize(
    "case", [LabelCase("=HYPERLINK(1)", "x", None), LabelCase("c1", "x", "@SUM(1)")]
)
def test_case_ids_and_types_cannot_be_spreadsheet_formulas(tmp_path: Path, case: LabelCase) -> None:
    store = CsvRatingsStore(tmp_path / "ratings.csv", dimension=None)
    with pytest.raises(ValueError, match="formula"):
        LabellingService((case,), store, SETUP)


def test_labelling_api_refuses_large_request_bodies(tmp_path: Path) -> None:
    service = LabellingService(
        (LabelCase("c1", "x", None),), CsvRatingsStore(tmp_path / "r.csv", dimension=None), SETUP
    )
    client = TestClient(
        create_labelling_app(service, static_dir=None, port=8765), base_url="http://127.0.0.1:8765"
    )
    response = client.put(
        "/api/label",
        content=b'{"notes": "' + b"a" * (1024 * 1024 + 10) + b'"}',
        headers={"X-Evalid": "label", "Content-Type": "application/json"},
    )
    assert response.status_code == 413


# --- Review of the hardening slice -----------------------------------------------------------


def test_gate_staging_file_never_writes_through_a_planted_link(tmp_path: Path) -> None:
    """A committed hard link (or symlink) at the old staging name must not redirect the
    report outside the repository."""
    consumer = tmp_path / "consumer"
    config = _gate(consumer)
    victim = tmp_path / "victim.txt"
    victim.write_text("keep me", encoding="utf-8")
    (consumer / "out").mkdir()
    os.link(victim, consumer / "out" / ".r.md.partial")

    assert main(["gate", "--config", str(config)]) == 0
    assert victim.read_text(encoding="utf-8") == "keep me"
    assert (consumer / "out" / "r.md").read_text(encoding="utf-8").startswith("# ")


@pytest.mark.parametrize(
    "value",
    [
        "//attacker.example/share/b.json",
        "\\\\attacker.example\\share\\b.json",
        "C:b.json",
        "/etc/b.json",
    ],
)
def test_gate_refuses_anchored_paths_before_touching_the_filesystem(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    config = _gate(tmp_path / "consumer", baseline=value)
    touched: list[str] = []
    original = Path.resolve

    def watch(self: Path, strict: bool = False) -> Path:
        if "attacker" in str(self) or "etc" in str(self):
            touched.append(str(self))
        return original(self, strict)

    monkeypatch.setattr(Path, "resolve", watch)
    assert main(["gate", "--config", str(config)]) == 2
    assert "relative path" in capsys.readouterr().err
    assert touched == []


def test_gate_outputs_may_not_go_into_git_metadata(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    config = _gate(repo, report=".git/x.md")
    assert main(["gate", "--config", str(config)]) == 2
    assert ".git" in capsys.readouterr().err


def test_gate_refuses_an_existing_non_regular_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    consumer = tmp_path / "consumer"
    config = _gate(consumer)
    (consumer / "out" / "r.md").mkdir(parents=True)
    assert main(["gate", "--config", str(config)]) == 2
    assert "not a regular file" in capsys.readouterr().err


def test_gate_refuses_a_symlinked_parent_folder(tmp_path: Path) -> None:
    consumer = tmp_path / "consumer"
    config = _gate(consumer)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    try:
        (consumer / "out").symlink_to(elsewhere, target_is_directory=True)
    except OSError:
        pytest.skip("Creating symlinks needs extra rights on this system.")
    assert main(["gate", "--config", str(config)]) == 2
    assert list(elsewhere.iterdir()) == []


@pytest.mark.parametrize(
    "value", ["x_www.f.example", "write to a@e.example", "x_https://e.example"]
)
def test_escape_cell_breaks_every_autolink_form(value: str) -> None:
    escaped = escape_cell(value)
    assert "www.f" not in escaped and "a@e" not in escaped and "https://" not in escaped


def test_code_spans_show_labels_exactly_without_breaking_tables() -> None:
    from evalid.adapters.markdown_text import code_span

    assert code_span("no_answer") == "`no_answer`"
    assert code_span("n/a&x") == "`n/a&x`"
    assert code_span("a`b") == "``a`b``"
    assert code_span("a|b", in_table=True) == "`a\\|b`"
    assert code_span("line\none") == "`line one`"


def test_reject_label_reads_exactly_in_the_classification_report(tmp_path: Path) -> None:
    pairs = [("billing", "billing")] * 6 + [("tech", "tech")] * 6 + [("tech", "no_answer")] * 3
    run = _classified(tmp_path / "run.json", pairs)
    out = tmp_path / "r.md"
    args = ["classification", "report", "--run", str(run), "--task", "binary"]
    args += ["--classes", "billing,tech", "--positive", "tech", "--reject-label", "no_answer"]
    assert main([*args, "--output", str(out)]) == 0
    assert "`no_answer`" in out.read_text(encoding="utf-8")


def test_output_may_not_overwrite_a_promptfoo_level_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run = write_export(tmp_path / "a.json", outcome_rows([True] * 10))
    before = run.read_bytes()
    args = ["repeated-measures", "--promptfoo", f"alpha={run}", "--promptfoo", str(run)]
    args += ["--factor", "provider", "--outcome", "pass-fail", "--output", str(run)]
    assert main(args) == 2
    assert "input" in capsys.readouterr().err
    assert run.read_bytes() == before


def test_output_may_not_be_a_hard_link_to_an_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = write_export(tmp_path / "b.json", outcome_rows([True] * 10))
    cand = write_export(tmp_path / "c.json", outcome_rows([True] * 10))
    link = tmp_path / "r.md"
    os.link(base, link)
    before = base.read_bytes()
    assert (
        main(["compare", "--baseline", str(base), "--candidate", str(cand), "--output", str(link)])
        == 2
    )
    assert base.read_bytes() == before


def test_node_and_python_runners_share_one_allowlist() -> None:
    from evalid.adapters.promptfoo_runner import _ALLOWED  # pyright: ignore[reportPrivateUsage]

    script = (ROOT / "scripts" / "run-eval.mjs").read_text(encoding="utf-8")
    block = script[script.index("new Set([") : script.index("]);")]
    assert set(re.findall(r'"([A-Z0-9_()]+)"', block)) == _ALLOWED
    assert "PROMPTFOO_CONFIG_DIR" in script


def test_labelling_api_refuses_bodies_of_unknown_length(tmp_path: Path) -> None:
    service = LabellingService(
        (LabelCase("c1", "x", None),), CsvRatingsStore(tmp_path / "r.csv", dimension=None), SETUP
    )
    client = TestClient(
        create_labelling_app(service, static_dir=None, port=8765), base_url="http://127.0.0.1:8765"
    )

    def chunks():  # noqa: ANN202
        yield b'{"rater": "a"}'

    response = client.put(
        "/api/label",
        content=chunks(),
        headers={"X-Evalid": "label", "Content-Type": "application/json"},
    )
    assert response.status_code == 413
