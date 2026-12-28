"""Edges of the trust boundaries that mutation testing found unchecked (DR-0041): gate config
values, the gate's output files, and Markdown escaping of labels from input files."""

import json
import os
from pathlib import Path

import pytest

from evalid.adapters.gate_config import read_gate_config
from evalid.adapters.gate_outputs import AtomicFileStore, GitHubActionsPublisher
from evalid.adapters.markdown_text import (
    code_span,
    escape_cell,
    one_sided_bounds_note,
    write_report,
)
from evalid.cli import main
from promptfoo_fixtures import outcome_rows, write_export


@pytest.fixture(autouse=True)
def _no_github_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


def _config(root: Path, gate: str = "", *, top: str = 'name = "consumer"\n') -> Path:
    (root / "evals").mkdir(parents=True, exist_ok=True)
    write_export(root / "evals" / "b.json", outcome_rows([True] * 200))
    write_export(root / "evals" / "c.json", outcome_rows([True] * 200))
    config = root / "eval-gate.toml"
    config.write_text(
        top + "[gate]\n"
        'baseline = "evals/b.json"\ncandidate = "evals/c.json"\n'
        'report = "out/r.md"\nsummary = "out/s.json"\n' + (gate or "margin = 0.05\n"),
        encoding="utf-8",
    )
    return config


# --- Gate config values --------------------------------------------------------------------


def test_unknown_top_level_keys_are_refused(tmp_path: Path) -> None:
    config = _config(tmp_path, top='name = "consumer"\nmargni = 0.05\n')
    with pytest.raises(ValueError, match="Unknown top-level keys.*margni"):
        read_gate_config(config)


@pytest.mark.parametrize("top", ['name = "   "\n', ""])
def test_the_consumer_name_must_be_non_empty_text(tmp_path: Path, top: str) -> None:
    with pytest.raises(ValueError, match="non-empty `name`"):
        read_gate_config(_config(tmp_path, top=top))


@pytest.mark.parametrize("margin", ["0", "0.0", "1", "1.0", "1.5"])
def test_a_margin_must_lie_strictly_between_zero_and_one(tmp_path: Path, margin: str) -> None:
    with pytest.raises(ValueError, match="`margin`"):
        read_gate_config(_config(tmp_path, f"margin = {margin}\n"))


@pytest.mark.parametrize("confidence", ["0", "1", "1.5", '"0.9"', "true"])
def test_a_confidence_level_must_be_a_number_strictly_between_zero_and_one(
    tmp_path: Path, confidence: str
) -> None:
    with pytest.raises(ValueError, match="`confidence`"):
        read_gate_config(_config(tmp_path, f"margin = 0.05\nconfidence = {confidence}\n"))


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("bootstrap_iterations", "-1"),
        ("bootstrap_iterations", "2.5"),
        ("bootstrap_iterations", '"100"'),
        ("seed", "true"),
        ("seed", "-3"),
    ],
)
def test_counts_must_be_non_negative_integers(tmp_path: Path, key: str, value: str) -> None:
    with pytest.raises(ValueError, match=f"`{key}`.*non-negative integer"):
        read_gate_config(_config(tmp_path, f"margin = 0.05\n{key} = {value}\n"))


def test_every_setting_in_the_config_is_used(tmp_path: Path) -> None:
    config = read_gate_config(
        _config(
            tmp_path,
            "margin = 0.04\nconfidence = 0.9\nbootstrap_iterations = 123\nseed = 7\n"
            "repeated = true\n",
        )
    )
    assert (config.margin, config.confidence_level) == (0.04, 0.9)
    assert (config.bootstrap_iterations, config.seed, config.repeated) == (123, 7, True)


def test_settings_left_out_take_the_documented_defaults(tmp_path: Path) -> None:
    config = read_gate_config(_config(tmp_path))
    assert config.confidence_level == 0.95
    assert (config.bootstrap_iterations, config.seed, config.repeated) == (10_000, 0, False)


@pytest.mark.parametrize("field", ["name", "baseline"])
def test_a_delete_character_is_refused_and_the_field_is_named(tmp_path: Path, field: str) -> None:
    config = _config(tmp_path)
    text = config.read_text(encoding="utf-8")
    old = 'name = "consumer"' if field == "name" else 'baseline = "evals/b.json"'
    config.write_text(text.replace(old, old[:-1] + '\\u007f"'), encoding="utf-8")
    with pytest.raises(ValueError, match=f"`{field}` in .*control character"):
        read_gate_config(config)


def test_a_blank_path_is_refused_and_the_field_is_named(tmp_path: Path) -> None:
    config = _config(tmp_path)
    text = config.read_text(encoding="utf-8")
    config.write_text(text.replace('"evals/b.json"', '"   "'), encoding="utf-8")
    with pytest.raises(ValueError, match="`baseline` as a path"):
        read_gate_config(config)


def test_an_output_linked_to_another_file_inside_the_repository_is_refused(
    tmp_path: Path,
) -> None:
    """The link stays inside the boundary, so only the symlink check can stop the write."""
    config = _config(tmp_path)
    readme = tmp_path / "README.md"
    readme.write_text("keep me", encoding="utf-8")
    (tmp_path / "out").mkdir()
    try:
        (tmp_path / "out" / "r.md").symlink_to(readme)
    except OSError:
        pytest.skip("Creating symlinks needs extra rights on this system.")
    with pytest.raises(ValueError, match="`report` .*symbolic link"):
        read_gate_config(config)
    assert main(["gate", "--config", str(config)]) == 2
    assert readme.read_text(encoding="utf-8") == "keep me"


# --- Gate outputs --------------------------------------------------------------------------


def test_the_gate_report_puts_its_settings_under_the_title(tmp_path: Path) -> None:
    config = _config(tmp_path, "margin = 0.05\nbootstrap_iterations = 100\n")
    assert main(["gate", "--config", str(config)]) == 0
    report = (tmp_path / "out" / "r.md").read_text(encoding="utf-8")
    first, second, third = report.splitlines()[:3]
    assert first.startswith("# ") and second == "" and third == "## Gate settings"
    assert report.index("## Gate settings") < report.index("## Decision")
    settings = _section(report, "## Gate settings")
    assert "- Margin: 5.0 percentage points" in settings
    assert "- Confidence level: 95%" in settings
    assert "- Gate result: passed" in settings


def test_a_blocked_gate_says_so_in_its_report(tmp_path: Path) -> None:
    config = _config(tmp_path, "margin = 0.05\nbootstrap_iterations = 100\n")
    write_export(tmp_path / "evals" / "c.json", outcome_rows([True] * 150 + [False] * 50))
    assert main(["gate", "--config", str(config)]) == 1
    report = (tmp_path / "out" / "r.md").read_text(encoding="utf-8")
    assert "- Gate result: blocked" in _section(report, "## Gate settings")


def _section(report: str, heading: str) -> str:
    """The text under one heading, up to the next heading of any level."""
    after = report.split(heading + "\n", 1)[1]
    return after.split("\n#", 1)[0]


def test_a_passing_gate_tells_github_actions_it_passed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = _config(tmp_path, "margin = 0.05\nbootstrap_iterations = 100\n")
    output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    assert main(["gate", "--config", str(config)]) == 0
    lines = output.read_text(encoding="utf-8").splitlines()
    assert sorted(line.split("=", 1)[0] for line in lines) == [
        "passed",
        "report",
        "status",
        "summary",
        "verdict",
    ]
    assert "passed=true" in lines
    assert f"summary={(tmp_path / 'out' / 's.json').resolve().as_posix()}" in lines


@pytest.mark.parametrize("value", ["a\nb", "a\rb"])
def test_github_output_values_may_not_hold_any_line_break(value: str) -> None:
    """Defence in depth: no public path reaches it today (verdicts are fixed words and the
    config refuses control characters in paths), so the guard is tested directly."""
    with pytest.raises(ValueError, match="line break"):
        GitHubActionsPublisher._line("verdict", value)  # pyright: ignore[reportPrivateUsage]


def test_outputs_are_staged_beside_their_targets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Staged in the target's folder, so the final rename is atomic on the same file system."""
    moves: list[tuple[Path, Path]] = []
    real_replace = os.replace

    def recording_replace(source: str | os.PathLike[str], target: str | os.PathLike[str]) -> None:
        moves.append((Path(source), Path(target)))
        real_replace(source, target)

    monkeypatch.setattr(os, "replace", recording_replace)
    targets = [tmp_path / "a" / "r.md", tmp_path / "b" / "c" / "s.json"]
    AtomicFileStore().replace_all([(target, "text") for target in targets])

    assert [target for _, target in moves] == targets
    assert all(source.parent == target.parent for source, target in moves)
    assert all(target.read_text(encoding="utf-8") == "text" for target in targets)
    assert sorted(p.name for p in tmp_path.rglob("*") if p.is_file()) == ["r.md", "s.json"]


def test_a_failed_write_removes_the_folders_and_files_it_created(tmp_path: Path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("a file where a folder is needed", encoding="utf-8")
    files = [(tmp_path / "new" / "deep" / "r.md", "report"), (blocker / "s.json", "summary")]

    with pytest.raises(OSError):
        AtomicFileStore().replace_all(files)

    assert not (tmp_path / "new").exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["blocker"]


# --- Markdown escaping ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("plain Xylophone text", "plain Xylophone text"),
        ("a\\b", "a\\\\b"),
        ("a&lt;b", "a&amp;lt;b"),
        ("a\r\nb", "a  b"),
        ("www.e.example", "www&#46;e.example"),
        ("a@e.example", "a&#64;e.example"),
        ("x https://e.example", "x https&#58;//e.example"),
    ],
)
def test_escape_cell_output_is_exact(value: str, expected: str) -> None:
    """A backslash or entity in a label can't undo an escape, line breaks can't end a table
    row, and autolinks are broken by an entity in the middle (DR-0038)."""
    assert escape_cell(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [("`a", "`` `a ``"), ("a`", "`` a` ``"), ("`", "`` ` ``"), ("", "``"), ("a|b", "`a|b`")],
)
def test_code_spans_pad_a_backtick_at_either_end(value: str, expected: str) -> None:
    """Markdown strips one space inside each fence, so a label starting or ending with a
    backtick still reads exactly. Outside a table a pipe is shown as it is: a code span
    decodes no escapes, so escaping it would show a stray backslash."""
    assert code_span(value) == expected


def test_a_report_can_be_written_into_folders_that_do_not_exist_yet(tmp_path: Path) -> None:
    destination = tmp_path / "a" / "b" / "report.md"
    write_report(destination, "# Report\n")
    assert destination.read_bytes() == b"# Report\n"


def test_the_summary_json_is_valid_and_complete(tmp_path: Path) -> None:
    config = _config(tmp_path, "margin = 0.05\nbootstrap_iterations = 100\nseed = 3\n")
    assert main(["gate", "--config", str(config)]) == 0
    summary = json.loads((tmp_path / "out" / "s.json").read_text(encoding="utf-8"))
    # Consumers parse by key, so the set of keys is the contract, not their order.
    assert set(summary) == {
        "consumer",
        "verdict",
        "passed",
        "status",
        "reasons",
        "explanation",
        "paired_cases",
        "excluded_cases",
        "missing_candidate_runs",
        "suite_changes",
        "cached_candidate_responses",
        "candidate_models",
        "baseline",
        "difference",
        "settings",
    }
    assert set(summary["difference"]) == {
        "estimate",
        "lower",
        "upper",
        "confidence_level",
        "method",
    }
    assert summary["difference"]["lower"] <= summary["difference"]["estimate"]
    assert summary["difference"]["estimate"] <= summary["difference"]["upper"]
    assert summary["settings"] == {
        "margin": 0.05,
        "repeated": False,
        "confidence_level": 0.95,
        "bootstrap_iterations": 100,
        "seed": 3,
        "block_on": "regression",
        "critical_tags": [],
        "critical_checks": [],
        "candidate_repeats": None,
        "allow_case_changes": False,
    }


@pytest.mark.parametrize(
    ("level", "whole", "one_sided"), [(0.9, "90%", "95%"), (0.8, "80%", "90%")]
)
def test_the_one_sided_bounds_note_states_both_levels(
    level: float, whole: str, one_sided: str
) -> None:
    note = one_sided_bounds_note(level, "χ² test")
    assert note.startswith(
        f"The interval is at {whole} because each end is a one-sided {one_sided}"
    )
    assert f"in {whole} of samples" in note


# --- Encodings and line endings ------------------------------------------------------------
# These pass on Linux whatever the code says, because UTF-8 and LF are its defaults. On
# Windows (cp1252, CRLF) they catch an output written without an explicit encoding or
# newline, which mutation testing cannot check there (DR-0041).

NON_ASCII = "ρ² café\nsecond line\n"


def test_reports_are_written_as_utf8_with_lf(tmp_path: Path) -> None:
    destination = tmp_path / "report.md"
    write_report(destination, NON_ASCII)
    assert destination.read_bytes() == NON_ASCII.encode("utf-8")


def test_gate_files_are_staged_as_utf8_without_newline_translation(tmp_path: Path) -> None:
    target = tmp_path / "s.json"
    AtomicFileStore().replace_all([(target, NON_ASCII)])
    assert target.read_bytes() == NON_ASCII.encode("utf-8")


def test_github_files_are_written_as_utf8(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = _config(
        tmp_path / "ρ-consumer",
        "margin = 0.05\nbootstrap_iterations = 100\n",
        top='name = "ρ² consumer"\n',
    )
    output, summary = tmp_path / "github-output", tmp_path / "step-summary"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert main(["gate", "--config", str(config)]) == 0
    assert "ρ-consumer" in output.read_bytes().decode("utf-8")
    assert "ρ² consumer" in summary.read_bytes().decode("utf-8")
