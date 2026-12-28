"""US-76, DR-0058: drift alerts, and a series built from runs."""

import csv
import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from evalid.cli import main, mcp_tools
from promptfoo_fixtures import PRIVATE_PROMPT, PRIVATE_RESPONSE, row, write_export

START = datetime(2026, 11, 1, 6, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _in_a_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


def _noise(n: int, seed: int = 3) -> list[float]:
    rng = random.Random(seed)
    return [round(0.8 + rng.uniform(-0.01, 0.01), 4) for _ in range(n)]


def _series(values: list[float]) -> None:
    lines = [f"{(START + timedelta(days=i)).isoformat()},{v}" for i, v in enumerate(values)]
    Path("s.csv").write_text("\n".join(["run_at,value", *lines]) + "\n", "utf-8")


def _drift(*extra: str, baseline: int = 20) -> int:
    argv = ["drift", "--data", "s.csv", "--baseline-runs", str(baseline), "--json", "out.json"]
    return main([*argv, *extra])


def _result() -> dict[str, Any]:
    return json.loads(Path("out.json").read_text("utf-8"))["result"]


def _export(day: int, passed: int = 45, cases: int = 60, **changes: Any) -> str:
    """One nightly export, with `passed` of its cases passing."""
    rows = [row(f"case-{i}", passed=i < passed, score=1.0) for i in range(cases)]
    for item in rows:
        item["latencyMs"] = 100
        item.update(changes)
    return _write(day, rows)


def _write(day: int, rows: list[dict[str, Any]]) -> str:
    path = Path(f"night-{day}.json")
    write_export(path, rows)
    document = json.loads(path.read_text("utf-8"))
    document["results"]["timestamp"] = (START + timedelta(days=day)).isoformat()
    path.write_text(json.dumps(document), "utf-8")
    return str(path)


def _add(*runs: str, metric: str = "pass_rate", extra: tuple[str, ...] = ()) -> int:
    return _drift("--add-run", *runs, "--metric", metric, *extra)


def _rows() -> list[dict[str, str]]:
    with Path("s.csv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


# The alert


@pytest.mark.parametrize(
    ("latest", "side", "code"),
    [
        (0.7, "below", 1),
        (0.7, "above", 0),
        (0.7, "either", 1),
        (0.9, "above", 1),
        (0.9, "below", 0),
        (0.9, "either", 1),
        (0.8, "either", 0),
    ],
)
def test_the_latest_run_alerts_on_the_chosen_side(latest: float, side: str, code: int) -> None:
    _series([*_noise(20), latest])
    assert _drift("--alert-on", side) == code
    alert = _result()["alert"]
    assert (alert["on"], alert["status"]) == (side, "alert" if code else "quiet")


def test_without_alert_on_a_signal_exits_0() -> None:
    _series([*_noise(20), 0.7])
    assert _drift() == 0
    assert _result()["alert"] is None


def test_an_old_signal_does_not_alert_again() -> None:
    _series([*_noise(20), 0.76, *([0.805] * 6)])
    assert _drift("--alert-on", "below") == 0
    assert any(run["xmr_beyond"] == "below" for run in _result()["runs"])


def test_a_lasting_shift_keeps_alerting_through_the_ewma() -> None:
    """No single run is beyond the XmR limits, so only the EWMA can see this one."""
    values = _noise(20)
    _series([*values, *([0.785] * 12)])
    assert _drift("--alert-on", "below") == 1
    latest = _result()["runs"][-1]
    assert (latest["xmr_beyond"], latest["ewma_beyond"]) == (None, "below")
    assert "EWMA" in _result()["alert"]["reason"]


def test_a_trend_alone_does_not_alert() -> None:
    values = [0.8 - 0.0004 * i + (0.01 if i % 2 else -0.01) for i in range(30)]
    _series(values)
    assert _drift("--alert-on", "below") == 0
    trend = _result()["trend"]
    assert trend["p_value"] is not None and trend["p_value"] < 0.05


def test_the_report_and_annotation_name_the_alert(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    _series([*_noise(20), 0.7, 0.7])
    assert _drift("--alert-on", "below", "--output", "d.md") == 1
    out = capsys.readouterr().err
    assert "::error title=Evalid drift::" in out
    report = Path("d.md").read_text("utf-8")
    assert "**Alert:**" in report and "2026-11-22" in report
    assert "first signal was at 2026-11-21" in report
    assert "17%" in report  # how often a series with no change alerts


def test_a_quiet_run_has_no_annotation(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    _series([*_noise(20), 0.8])
    assert _drift("--alert-on", "below") == 0
    assert "::error" not in capsys.readouterr().err


# No chart yet


def test_collecting_the_baseline_exits_0(capsys: pytest.CaptureFixture[str]) -> None:
    _series(_noise(20))
    assert _drift("--alert-on", "below", "--output", "d.md") == 0
    assert _result()["status"] == "collecting"
    assert "20 of 20" in capsys.readouterr().out
    assert "20 of 20" in Path("d.md").read_text("utf-8")
    assert _drift() == 2  # as before, without an alert or a run to add


def test_too_small_a_baseline_is_refused_before_recording() -> None:
    assert _drift("--add-run", _export(0), "--metric", "pass_rate", baseline=5) == 2
    assert not Path("s.csv").exists()


@pytest.mark.parametrize(
    ("latest", "side", "code"),
    [(1.0, "below", 0), (0.9, "below", 1), (0.9, "above", 0), (0.9, "either", 1)],
)
def test_a_baseline_that_never_varied(latest: float, side: str, code: int) -> None:
    _series([1.0] * 22 + [latest])
    assert _drift("--alert-on", side) == code
    assert _result()["status"] == ("alert" if code else "quiet")
    assert "same value" in _result()["message"]


# Adding runs


def test_nightly_runs_build_a_series_that_alerts() -> None:
    counts = [45, 46, 44, 45, 46, 45, 44, 46, 45, 45]
    for day, passed in enumerate(counts):
        assert (
            _drift(
                "--add-run",
                _export(day, passed),
                "--metric",
                "pass_rate",
                "--alert-on",
                "below",
                baseline=9,
            )
            == 0
        )
    assert _add(_export(10, 20), extra=("--alert-on", "below", "--baseline-runs", "9")) == 1
    rows = _rows()
    assert [float(r["value"]) for r in rows] == [c / 60 for c in [*counts, 20]]
    assert rows[0]["run_at"] == START.isoformat()
    assert {(r["metric"], r["cases"], r["unmeasured"]) for r in rows} == {("pass_rate", "60", "0")}
    assert len({r["suite"] for r in rows}) == 1
    text = Path("s.csv").read_text("utf-8")
    assert not any(s in text for s in (PRIVATE_PROMPT, PRIVATE_RESPONSE, "case-1"))


def test_several_runs_at_once_and_again() -> None:
    runs = [_export(day, 45 + day % 2) for day in (2, 0, 1)]
    assert _add(*runs) == 0
    before = Path("s.csv").read_bytes()
    assert [r["run_at"][:10] for r in _rows()] == ["2026-11-01", "2026-11-02", "2026-11-03"]
    assert _add(*runs) == 0
    assert Path("s.csv").read_bytes() == before


def test_a_recorded_series_needs_no_metric() -> None:
    _add(*[_export(day, 45 + day % 2) for day in range(10)])
    assert _drift(baseline=8) == 0
    assert _result()["metric"] == "pass rate"
    assert _drift("--metric", "latency", baseline=8) == 2


def test_repeats_are_averaged_within_a_case_first() -> None:
    a = [row("a", passed=p, score=1.0) for p in (True, True, True, False)]
    b = [row("b", passed=False, score=1.0) for _ in range(4)]
    assert _add(_write(0, a + b)) == 0
    assert float(_rows()[0]["value"]) == 0.375


def test_latency_is_a_geometric_mean() -> None:
    rows = [row(f"case-{i}", passed=True, score=1.0) for i in range(2)]
    rows[0]["latencyMs"], rows[1]["latencyMs"] = 100, 10_000
    assert _add(_write(0, rows), metric="latency") == 0
    assert float(_rows()[0]["value"]) == pytest.approx(1000)


def test_few_unmeasured_cases_are_counted_and_many_refused(
    capsys: pytest.CaptureFixture[str],
) -> None:
    def night(day: int, errors: int) -> str:
        rows = [
            row(f"case-{i}", passed=i < 45, score=1.0, error=i >= 60 - errors) for i in range(60)
        ]
        return _write(day, rows)

    assert _add(night(0, 3)) == 0
    assert _rows()[0]["unmeasured"] == "3"
    assert float(_rows()[0]["value"]) == 45 / 57
    capsys.readouterr()
    assert _add(night(1, 4)) == 2
    assert "4 of 60" in capsys.readouterr().err
    assert len(_rows()) == 1


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda: _export(5, response={"output": "x", "cached": True}), "cache"),
        (lambda: _export(5, response={"metadata": {"http": {"status": 401}}}), "401"),
        (lambda: _export(5, cases=59), "suite"),
        (lambda: _export(5, provider={"id": "echo", "label": "other"}), "models"),
        (lambda: _export(-1), "older"),
        (lambda: _export(0, passed=10), "already"),
    ],
)
def test_runs_that_would_mislead_are_refused(
    make: Any, message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _add(_export(0), _export(1)) == 0
    before = Path("s.csv").read_bytes()
    capsys.readouterr()
    assert _add(make()) == 2
    assert message in capsys.readouterr().err
    assert Path("s.csv").read_bytes() == before


def test_one_bad_run_records_none() -> None:
    assert _add(_export(0), _export(1, cases=59)) == 2
    assert not Path("s.csv").exists()


def test_another_metric_or_a_hand_made_series_is_refused(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert _add(_export(0)) == 0
    assert _add(_export(1), metric="latency") == 2
    assert "pass_rate" in capsys.readouterr().err
    _series(_noise(3))
    assert _add(_export(40)) == 2
    assert "--add-run" in capsys.readouterr().err


def test_a_metric_is_required_and_known(capsys: pytest.CaptureFixture[str]) -> None:
    assert _drift("--add-run", _export(0)) == 2
    assert _add(_export(0), metric="pass rate") == 2
    assert "pass_rate, score, latency or cost" in capsys.readouterr().err


def test_a_run_without_a_time_needs_one(capsys: pytest.CaptureFixture[str]) -> None:
    Path("n.jsonl").write_text('{"case_id": "a", "outcome": "pass"}\n', "utf-8")
    assert _add("n.jsonl") == 2
    assert "--run-at" in capsys.readouterr().err
    assert _add("n.jsonl", extra=("--run-at", "2026-11-01T06:00:00")) == 2
    assert _add("n.jsonl", extra=("--run-at", "2026-11-01T06:00:00Z")) == 0
    assert _rows()[0]["run_at"].startswith("2026-11-01T06:00:00")
    assert _add(_export(3), extra=("--run-at", "2026-11-09T06:00:00Z")) == 2  # it has its own
    assert _drift("--run-at", "2026-11-09T06:00:00Z") == 2  # nothing to add


def test_an_inspect_log_brings_its_time() -> None:
    log = {
        "version": 2,
        "status": "success",
        "eval": {"task": "t", "model": "openai/m", "created": "2026-11-01T08:00:00+02:00"},
        "samples": [
            {"id": i, "epoch": 1, "scores": {"match": {"value": "C" if i else "I"}}}
            for i in range(4)
        ],
    }
    Path("log.json").write_text(json.dumps(log), "utf-8")
    assert _add("log.json") == 0
    assert _rows()[0]["run_at"] == "2026-11-01T08:00:00+02:00"
    assert float(_rows()[0]["value"]) == 0.75


def test_a_series_that_is_a_link_or_the_run_is_refused() -> None:
    run = _export(0)
    assert (
        main(
            [
                "drift",
                "--data",
                run,
                "--baseline-runs",
                "8",
                "--add-run",
                run,
                "--metric",
                "pass_rate",
            ]
        )
        == 2
    )
    try:
        Path("s.csv").symlink_to("elsewhere.csv")
    except OSError:
        pytest.skip("creating symlinks needs extra rights here")
    assert _add(run) == 2
    assert not Path("elsewhere.csv").exists()


def test_agents_can_ask_for_alerts_but_not_add_runs() -> None:
    (tool,) = [tool for tool in mcp_tools() if tool.name == "drift"]
    names = {argument.name for argument in tool.arguments}
    assert "alert-on" in names
    assert not names & {"add-run", "run-at", "scorer"}


# From the review: recovery, steady suites, and what the series can notice


@pytest.mark.parametrize("bad", [0.3, 0.7])
def test_a_recovered_suite_is_quiet_the_next_night(bad: float) -> None:
    values = _noise(20)
    _series([*values, bad])
    assert _drift("--alert-on", "below") == 1
    _series([*values, bad, 0.8])
    assert _drift("--alert-on", "below") == 0


def test_the_first_signal_is_the_start_of_the_current_stretch() -> None:
    _series([*_noise(20), 0.7, *([0.805] * 6), 0.7, 0.7])
    assert _drift("--alert-on", "below") == 1
    assert "first signal was at 2026-11-28" in _result()["alert"]["reason"]


def _nights(counts: list[int]) -> list[str]:
    return [_export(day, passed) for day, passed in enumerate(counts)]


@pytest.mark.parametrize("baseline", [[60] * 20, [60] * 18 + [59, 60]])
def test_one_flaky_case_does_not_alert_a_steady_suite(baseline: list[int]) -> None:
    below = ("--alert-on", "below")
    assert _add(*_nights([*baseline, 59]), extra=below) == 0
    assert _result()["sigma"] == pytest.approx(1 / 60)
    assert _add(_export(21, 56), extra=(*below, "--output", "d.md")) == 1
    assert "one case" in Path("d.md").read_text("utf-8")


def test_a_lasting_drop_of_two_cases_in_a_steady_suite_alerts() -> None:
    assert _add(*_nights([60] * 20 + [58] * 7), extra=("--alert-on", "below")) == 1


def test_many_errored_repeats_are_refused(capsys: pytest.CaptureFixture[str]) -> None:
    rows = [
        row(f"case-{i}", passed=True, score=1.0, error=repeat > 0)
        for i in range(60)
        for repeat in range(5)
    ]
    assert _add(_write(0, rows)) == 2
    assert "240 of 300" in capsys.readouterr().err


def test_unmeasured_cases_are_shown_with_the_run() -> None:
    rows = [row(f"case-{i}", passed=i < 30, score=1.0, error=i >= 58) for i in range(60)]
    runs = _nights([45 + day % 2 for day in range(20)])
    assert _add(*runs, _write(20, rows), extra=("--alert-on", "below", "--output", "d.md")) == 1
    assert "2 of its cases weren't measured" in _result()["alert"]["reason"]
    assert "| Unmeasured |" in Path("d.md").read_text("utf-8")


def _change(day: int, **changes: Any) -> str:
    rows = [row(f"case-{i}", passed=i < 45, score=1.0) for i in range(60)]
    for item in rows:
        item.update(changes)
    return _write(day, rows)


def _edited() -> str:
    rows = [row(f"case-{i}", passed=i < 45, score=1.0) for i in range(60)]
    rows[0]["testCase"] = {
        "metadata": {"case_id": "case-0"},
        "vars": {"prompt": PRIVATE_PROMPT},
        "assert": [{"type": "contains", "value": "new"}],
    }
    return _write(1, rows)


def _repeated() -> str:
    rows = [row(f"case-{i}", passed=i < 45, score=1.0) for i in range(60) for _ in range(2)]
    return _write(1, rows)


@pytest.mark.parametrize(
    "second",
    [
        lambda: _change(1, provider={"id": "openai:gpt-5", "label": "prod"}),
        lambda: _change(1, provider={"id": "openai:gpt-4o", "label": "prod"}, promptId="other"),
        _edited,
        _repeated,
    ],
    ids=["model behind a label", "prompt", "edited check", "repeats"],
)
def test_a_changed_setup_is_refused(second: Any, capsys: pytest.CaptureFixture[str]) -> None:
    same = {"provider": {"id": "openai:gpt-4o", "label": "prod"}}
    plain = second in (_edited, _repeated)
    assert _add(_change(0, **({} if plain else same))) == 0
    assert _add(_change(2, **({} if plain else same))) == 0  # nothing changed
    Path("s.csv").write_text("\n".join(Path("s.csv").read_text("utf-8").splitlines()[:2]), "utf-8")
    capsys.readouterr()
    assert _add(second()) == 2
    err = capsys.readouterr().err
    assert "isn't of the same suite" in err
    assert not any(s in err for s in ("gpt", "prod", PRIVATE_PROMPT, PRIVATE_RESPONSE, "case-"))


def test_an_inspect_model_change_is_refused() -> None:
    for day, model in ((1, "openai/a"), (2, "openai/b")):
        log = {
            "version": 2,
            "status": "success",
            "eval": {"task": "t", "model": model, "created": f"2026-11-0{day}T08:00:00Z"},
            "samples": [{"id": "x", "epoch": 1, "scores": {"match": {"value": "C"}}}],
        }
        Path(f"log{day}.json").write_text(json.dumps(log), "utf-8")
    assert _add("log1.json") == 0
    assert _add("log2.json") == 2


def test_a_file_that_mixes_suites_is_refused() -> None:
    _add(*_nights([45, 46]))
    lines = Path("s.csv").read_text("utf-8").splitlines()
    suite = _rows()[1]["suite"]
    lines[2] = lines[2].replace(suite, "0" * 64)
    Path("s.csv").write_text("\n".join(lines) + "\n", "utf-8")
    assert _drift("--alert-on", "below") == 2


def test_a_series_with_its_rows_deleted_starts_again() -> None:
    _add(_export(0))
    Path("s.csv").write_text(Path("s.csv").read_text("utf-8").splitlines()[0] + "\n", "utf-8")
    assert _add(_export(1, cases=59)) == 0
    assert len(_rows()) == 1


def test_a_never_varied_alert_is_annotated(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    _series([1.0] * 20 + [0.9])
    assert _drift("--alert-on", "below") == 1
    assert "::error title=Evalid drift::" in capsys.readouterr().err


def test_nothing_private_reaches_the_report_or_json() -> None:
    assert (
        _add(*_nights([45, 46] * 10 + [20]), extra=("--alert-on", "below", "--output", "d.md")) == 1
    )
    for name in ("d.md", "out.json", "s.csv"):
        text = Path(name).read_text("utf-8")
        assert not any(s in text for s in (PRIVATE_PROMPT, PRIVATE_RESPONSE, "case-", "local-fake"))
