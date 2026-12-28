"""Generic JSONL and Inspect AI logs as inputs to compare, gate, means and classification
compare (DR-0047)."""

import json
import shutil
import zipfile
from pathlib import Path
from typing import Any

import pytest

from evalid import cli

ROOT = Path(__file__).resolve().parents[1]
GETTING_STARTED = ROOT / "examples" / "getting-started"
JSONL = ROOT / "examples" / "jsonl"
INSPECT = ROOT / "examples" / "inspect-ai" / "logs"
ZSTD = hasattr(zipfile, "ZIP_ZSTANDARD")


@pytest.fixture(autouse=True)
def _no_github_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


def _run(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, dict[str, Any], str]:
    try:
        code = cli.main([*argv, "--json", "-"])
    except SystemExit as exit_:
        code = exit_.code if isinstance(exit_.code, int) else 2
    out, err = capsys.readouterr()
    return code, json.loads(out) if out.strip() else {}, err


def _compare(baseline: Path, candidate: Path, tmp_path: Path, *extra: str) -> list[str]:
    argv = ["compare", "--baseline", str(baseline), "--candidate", str(candidate)]
    return [*argv, "--output", str(tmp_path / "c.md"), *extra]


def _without_versions(result: dict[str, Any]) -> dict[str, Any]:
    result = json.loads(json.dumps(result))
    for side in ("baseline", "candidate"):
        result[side].pop("label")
    return result


# JSONL


def test_jsonl_compare_matches_the_promptfoo_exports_it_copies(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pf = GETTING_STARTED / "results-v1.json", GETTING_STARTED / "results-v2.json"
    jl = JSONL / "baseline.jsonl", JSONL / "candidate.jsonl"
    code, expected, _ = _run(_compare(*pf, tmp_path), capsys)
    assert code == 0
    code, got, _ = _run(_compare(*jl, tmp_path), capsys)
    assert code == 0
    assert got["verdict"] == "improved"
    assert _without_versions(got["result"]) == _without_versions(expected["result"])


def test_jsonl_means_and_classification_match_promptfoo(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for kind in ("means", "classification"):
        results: list[dict[str, Any]] = []
        for base, cand in (
            (GETTING_STARTED / "results-v1.json", GETTING_STARTED / "results-v2.json"),
            (JSONL / "baseline.jsonl", JSONL / "candidate.jsonl"),
        ):
            if kind == "means":
                argv = ["means", "--baseline", str(base), "--candidate", str(cand)]
                argv += ["--metric", "score"]
            else:
                argv = ["classification", "compare", "--baseline", str(base)]
                argv += ["--candidate", str(cand), "--task", "multiclass"]
                argv += ["--classes", "billing,technical,account,shipping"]
            code, data, err = _run([*argv, "--output", str(tmp_path / "r.md")], capsys)
            assert code == 0, err
            result = data["result"]
            for key in ("label", "baseline", "candidate"):
                if isinstance(result.get(key), dict):
                    result[key].pop("label", None)
                elif key == "label":
                    result.pop(key, None)
            results.append(result)
        assert results[0] == results[1], kind


def test_formats_may_be_mixed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    argv = _compare(GETTING_STARTED / "results-v1.json", JSONL / "candidate.jsonl", tmp_path)
    code, data, _ = _run(argv, capsys)
    assert code == 0
    assert data["result"]["paired_count"] == 60


def test_jsonl_tolerates_bom_crlf_blank_lines_and_extra_fields(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [
        {"case_id": "a", "outcome": "pass", "prompt": "SECRET PROMPT TEXT"},
        {"case_id": "b", "outcome": "fail", "output": "SECRET OUTPUT TEXT"},
    ]
    text = "\ufeff" + "\r\n".join(json.dumps(r) for r in rows) + "\r\n\r\n"
    base = tmp_path / "b.jsonl"
    base.write_text(text, encoding="utf-8", newline="")
    cand = tmp_path / "c.jsonl"
    cand.write_text(text, encoding="utf-8", newline="")
    code, data, _ = _run(_compare(base, cand, tmp_path), capsys)
    assert code == 0
    assert data["result"]["paired_count"] == 2
    report = (tmp_path / "c.md").read_text(encoding="utf-8")
    assert "SECRET" not in report + json.dumps(data)


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("not json", "line 2"),
        ('["a list"]', "line 2"),
        ('{"outcome": "pass"}', "case_id"),
        ('{"case_id": "  ", "outcome": "pass"}', "case_id"),
        ('{"case_id": "x", "outcome": "passed"}', "outcome"),
        ('{"case_id": "x"}', "outcome"),
        ('{"case_id": "x", "outcome": "pass", "score": NaN}', "line 2"),
        ('{"case_id": "x", "outcome": "pass", "tags": "a"}', "tags"),
        ('{"case_id": "a\\nb", "outcome": "pass"}', "case_id"),
    ],
)
def test_bad_jsonl_lines_are_refused_with_the_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], line: str, message: str
) -> None:
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"case_id": "ok", "outcome": "pass"}\n' + line + "\n", encoding="utf-8")
    code, data, _ = _run(_compare(bad, JSONL / "candidate.jsonl", tmp_path), capsys)
    assert code == 2
    assert data["error"]["kind"] == "refused_input"
    assert message in data["error"]["message"]
    assert "bad.jsonl" in data["error"]["message"]


def test_an_empty_jsonl_file_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    empty = tmp_path / "empty.jsonl"
    empty.write_text("\n\n", encoding="utf-8")
    code, data, _ = _run(_compare(empty, JSONL / "candidate.jsonl", tmp_path), capsys)
    assert code == 2
    assert "no case" in data["error"]["message"]


def test_jsonl_means_on_latency_and_cost(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["means", "--baseline", str(JSONL / "baseline.jsonl")]
    argv += ["--candidate", str(JSONL / "candidate.jsonl"), "--metric", "latency"]
    code, data, err = _run([*argv, "--output", str(tmp_path / "m.md")], capsys)
    assert code == 0, err
    assert data["result"]["metric"] == "latency (ms)"


# Inspect AI


def _inspect_reference(name: str, scorer: str, metric: str) -> float:
    log = json.loads((INSPECT / name).read_text(encoding="utf-8"))
    [entry] = [s for s in log["results"]["scores"] if s["name"] == scorer]
    return float(entry["metrics"][metric]["value"])


def test_inspect_compare_matches_inspects_own_accuracy(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = _compare(INSPECT / "v1.json", INSPECT / "v2.json", tmp_path, "--scorer", "match")
    code, data, err = _run(argv, capsys)
    assert code == 0, err
    result = data["result"]
    for side, name in (("baseline", "v1.json"), ("candidate", "v2.json")):
        summary = result[side]
        scored = summary["passes"] + summary["failures"]
        assert summary["passes"] / scored == pytest.approx(
            _inspect_reference(name, "match", "accuracy")
        )
    assert result["candidate"]["errors"] == 1
    assert result["excluded_error_pairs"] == 1
    assert result["paired_count"] == 11


@pytest.mark.skipif(not ZSTD, reason="Zstandard in zipfile needs Python 3.14.")
def test_an_eval_archive_reads_the_same_as_its_json_log(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    results: list[dict[str, Any]] = []
    for suffix in ("json", "eval"):
        files = INSPECT / f"v1.{suffix}", INSPECT / f"v2.{suffix}"
        code, data, err = _run(_compare(*files, tmp_path, "--scorer", "match"), capsys)
        assert code == 0, err
        results.append(_without_versions(data["result"]))
    assert results[0] == results[1]


def test_a_deflate_eval_archive_reads_on_any_python(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = json.loads((INSPECT / "v1.json").read_text(encoding="utf-8"))
    archive = tmp_path / "v1.eval"
    header = {k: v for k, v in source.items() if k not in ("samples", "reductions")}
    summaries = [
        {k: s.get(k) for k in ("id", "epoch", "scores", "error", "limit")}
        for s in source["samples"]
    ]
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("header.json", json.dumps(header))
        zf.writestr("summaries.json", json.dumps(summaries))
        for sample in source["samples"]:  # present, as in a real archive, and never opened
            zf.writestr(f"samples/{sample['id']}_epoch_1.json", json.dumps(sample))
    argv = _compare(archive, INSPECT / "v1.json", tmp_path, "--scorer", "match")
    code, data, err = _run(argv, capsys)
    assert code == 0, err
    assert data["result"]["baseline"]["passes"] == 8


def test_an_eval_archive_never_opens_sample_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[str] = []
    real_open = zipfile.ZipFile.open

    def spy(self: zipfile.ZipFile, name: Any, mode: Any = "r", *args: Any, **kwargs: Any) -> Any:
        if mode == "r":  # writing the test archive goes through open() too
            opened.append(name if isinstance(name, str) else name.filename)
        return real_open(self, name, mode, *args, **kwargs)

    monkeypatch.setattr(zipfile.ZipFile, "open", spy)
    test_a_deflate_eval_archive_reads_on_any_python(tmp_path, capsys)
    assert opened
    assert all(not name.startswith("samples/") for name in opened)


def test_zstandard_without_support_names_the_conversion(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def unsupported(*args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError("That compression method is not supported")

    monkeypatch.setattr(zipfile.ZipFile, "read", unsupported)
    monkeypatch.setattr(zipfile.ZipFile, "open", unsupported)
    argv = _compare(INSPECT / "v1.eval", INSPECT / "v2.json", tmp_path, "--scorer", "match")
    code, data, _ = _run(argv, capsys)
    assert code == 2
    assert "inspect log convert" in data["error"]["message"]


def test_several_scorers_need_a_choice(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, data, _ = _run(_compare(INSPECT / "v1.json", INSPECT / "v2.json", tmp_path), capsys)
    assert code == 2
    message = data["error"]["message"]
    assert "--scorer" in message
    assert "match" in message
    assert "length_ratio" in message
    argv = _compare(INSPECT / "v1.json", INSPECT / "v2.json", tmp_path, "--scorer", "nope")
    code, data, _ = _run(argv, capsys)
    assert code == 2
    assert "nope" in data["error"]["message"]


def test_scorer_applies_only_to_inspect_logs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = _compare(JSONL / "baseline.jsonl", JSONL / "candidate.jsonl", tmp_path)
    code, data, _ = _run([*argv, "--scorer", "match"], capsys)
    assert code == 2
    assert "Inspect" in data["error"]["message"]


def test_a_numeric_scorer_is_refused_for_pass_fail_and_used_for_means(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = _compare(INSPECT / "v1.json", INSPECT / "v2.json", tmp_path, "--scorer", "length_ratio")
    code, data, _ = _run(argv, capsys)
    assert code == 2
    assert "means" in data["error"]["message"]
    argv = ["means", "--baseline", str(INSPECT / "v1.json"), "--candidate"]
    argv += [str(INSPECT / "v2.json"), "--metric", "score", "--scorer", "length_ratio"]
    code, data, err = _run([*argv, "--output", str(tmp_path / "m.md")], capsys)
    assert code == 0, err
    log = json.loads((INSPECT / "v1.json").read_text(encoding="utf-8"))
    values = [s["scores"]["length_ratio"]["value"] for s in log["samples"]]
    [baseline] = [g for g in data["result"]["groups"] if g["name"] == "baseline"]
    paired = values[:11]  # case-12 errored in the candidate, so it has no pair
    assert baseline["mean"] == pytest.approx(sum(paired) / len(paired))
    assert sum(values) / len(values) == pytest.approx(
        _inspect_reference("v1.json", "length_ratio", "mean")
    )


def _edited_log(tmp_path: Path, edit: Any) -> Path:
    log = json.loads((INSPECT / "v1.json").read_text(encoding="utf-8"))
    edit(log)
    path = tmp_path / "edited.json"
    path.write_text(json.dumps(log), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("value", "outcome"),
    [
        ("C", "pass"), ("I", "fail"), ("N", "fail"), (True, "pass"), (False, "fail"),
        (1, "pass"), (0, "fail"), (1.0, "pass"), ("yes", "pass"), ("No", "fail"),
        ("TRUE", "pass"), ("false", "fail"),
    ],
)  # fmt: skip
def test_pass_fail_values(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], value: object, outcome: str
) -> None:
    def edit(log: dict[str, Any]) -> None:
        for sample in log["samples"]:
            sample["scores"]["match"]["value"] = value

    path = _edited_log(tmp_path, edit)
    code, data, err = _run(_compare(path, path, tmp_path, "--scorer", "match"), capsys)
    assert code == 0, err
    assert data["result"]["baseline"]["passes"] == (12 if outcome == "pass" else 0)


@pytest.mark.parametrize("value", ["P", 0.5, 2, "c", "maybe", [1], {"a": 1}, None])
def test_values_with_no_pass_fail_meaning_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], value: object
) -> None:
    def edit(log: dict[str, Any]) -> None:
        log["samples"][0]["scores"]["match"]["value"] = value

    path = _edited_log(tmp_path, edit)
    code, data, _ = _run(_compare(path, path, tmp_path, "--scorer", "match"), capsys)
    assert code == 2
    assert "case-01" in data["error"]["message"]


def test_unscored_and_failed_samples_count_as_errors(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def edit(log: dict[str, Any]) -> None:
        samples = log["samples"]
        samples[0]["scores"]["match"]["value"] = float("nan")
        samples[1]["scores"]["match"]["reason"] = "excluded"
        samples[2]["limit"] = {"type": "token", "limit": 10.0}  # scored, so it counts
        samples[3]["error"] = {"message": "boom", "traceback": "", "traceback_ansi": ""}
        del samples[4]["scores"]["match"]

    path = _edited_log(tmp_path, edit)
    code, data, err = _run(
        _compare(path, INSPECT / "v1.json", tmp_path, "--scorer", "match"), capsys
    )
    assert code == 0, err
    assert data["result"]["baseline"]["errors"] == 4


@pytest.mark.parametrize("status", ["started", "cancelled", "error"])
def test_unfinished_logs_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], status: str
) -> None:
    def edit(log: dict[str, Any]) -> None:
        log["status"] = status

    path = _edited_log(tmp_path, edit)
    code, data, _ = _run(_compare(path, path, tmp_path, "--scorer", "match"), capsys)
    assert code == 2
    assert status in data["error"]["message"]


def test_epochs_are_repeated_runs(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    log = INSPECT / "epochs-v1.json"
    argv = _compare(log, log, tmp_path, "--scorer", "match", "--repeated")
    code, data, err = _run(argv, capsys)
    assert code == 0, err
    assert data["result"]["baseline"]["case_count"] == 24
    assert data["result"]["paired_count"] == 12


def test_inspect_latency_and_classification_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["means", "--baseline", str(INSPECT / "v1.json"), "--candidate"]
    argv += [str(INSPECT / "v2.json"), "--metric", "latency", "--scorer", "match"]
    code, data, _ = _run([*argv, "--output", str(tmp_path / "m.md")], capsys)
    assert code == 2
    assert "latency" in data["error"]["message"]
    argv = ["classification", "compare", "--baseline", str(INSPECT / "v1.json"), "--candidate"]
    argv += [str(INSPECT / "v2.json"), "--task", "binary", "--classes", "a,b", "--positive", "a"]
    code, data, _ = _run([*argv, "--output", str(tmp_path / "k.md")], capsys)
    assert code == 2
    assert "Inspect" in data["error"]["message"]


def test_inspect_reports_hold_no_inputs_or_outputs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = _compare(INSPECT / "v1.json", INSPECT / "v2.json", tmp_path, "--scorer", "match")
    code, data, _ = _run(argv, capsys)
    assert code == 0
    text = (tmp_path / "c.md").read_text(encoding="utf-8") + json.dumps(data)
    for leaked in ("question 1", "Default output", "planned failure", "Traceback"):
        assert leaked not in text


def test_gate_reads_an_inspect_scorer_from_its_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / ".git").mkdir()
    for name in ("v1.json", "v2.json"):
        shutil.copy(INSPECT / name, tmp_path / name)
    config = tmp_path / "eval-gate.toml"
    config.write_text(
        'name = "inspect"\n[gate]\nbaseline = "v1.json"\ncandidate = "v2.json"\n'
        'scorer = "match"\nmargin = 0.05\nreport = "out/r.md"\nsummary = "out/s.json"\n',
        encoding="utf-8",
    )
    code, data, err = _run(["gate", "--config", str(config)], capsys)
    assert code in (0, 1), err
    assert data["result"]["result"]["paired_count"] == 11


def test_a_promptfoo_file_is_told_apart_without_parsing_it(tmp_path: Path) -> None:
    from evalid.adapters.run_formats import input_format

    assert input_format(GETTING_STARTED / "results-v1.json") == "promptfoo"
    assert input_format(INSPECT / "v1.json") == "inspect"
    assert input_format(INSPECT / "v1.eval") == "inspect"
    assert input_format(JSONL / "baseline.jsonl") == "jsonl"
    renamed = tmp_path / "log.zip.json"
    shutil.copy(INSPECT / "v1.eval", renamed)
    assert input_format(renamed) == "inspect"


def test_an_inspect_log_with_reordered_keys_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log = json.loads((INSPECT / "v1.json").read_text(encoding="utf-8"))
    reordered = {"eval": log.pop("eval"), **log}
    path = tmp_path / "reordered.json"
    path.write_text(json.dumps(reordered), encoding="utf-8")
    code, data, _ = _run(_compare(path, path, tmp_path), capsys)
    assert code == 2
    assert "looks like an Inspect AI log" in data["error"]["message"]
    assert "inspect log convert" in data["error"]["message"]


# Untrusted input: every malformed file is a refusal (exit 2), never a crash (exit 3).

HUGE = "9" * 400


@pytest.mark.parametrize(
    "line",
    [
        '{"case_id": "a", "outcome": "pass", "score": ' + HUGE + "}",
        '{"case_id": "a", "outcome": "pass", "x": ' + "[" * 100_000 + "}",
    ],
    ids=["huge-integer", "deep-nesting"],
)
def test_hostile_jsonl_is_refused_not_crashed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], line: str
) -> None:
    bad = tmp_path / "bad.jsonl"
    bad.write_text(line + "\n", encoding="utf-8")
    code, data, _ = _run(_compare(bad, JSONL / "candidate.jsonl", tmp_path), capsys)
    assert code == 2
    assert data["error"]["kind"] == "refused_input"


def _archive(tmp_path: Path, summaries: bytes, method: int = zipfile.ZIP_DEFLATED) -> Path:
    source = json.loads((INSPECT / "v1.json").read_text(encoding="utf-8"))
    header = {k: v for k, v in source.items() if k not in ("samples", "reductions")}
    path = tmp_path / "hostile.eval"
    with zipfile.ZipFile(path, "w", compression=method) as zf:
        zf.writestr("header.json", json.dumps(header))
        zf.writestr("summaries.json", summaries)
    return path


def _corrupt_member(path: Path, name: bytes) -> None:
    data = bytearray(path.read_bytes())
    start = data.index(name) + len(name)  # the local header's name; the data follows
    for offset in range(start, start + 40):
        data[offset] ^= 0xFF
    path.write_bytes(bytes(data))


def test_hostile_eval_archives_are_refused_not_crashed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    deep = _archive(tmp_path, b"[" * 100_000)
    huge = _archive(
        tmp_path / "x" if (tmp_path / "x").mkdir() is None else tmp_path,
        json.dumps([{"id": "a", "epoch": 1, "scores": {"match": {"value": 1}}}])
        .replace("1}}", HUGE + "}}")
        .encode(),
    )
    corrupt_dir = tmp_path / "corrupt"
    corrupt_dir.mkdir()
    corrupt = _archive(corrupt_dir, json.dumps([{"id": "a"}] * 2000).encode())
    _corrupt_member(corrupt, b"summaries.json")
    for path in (deep, huge, corrupt):
        code, data, err = _run(_compare(path, path, tmp_path, "--scorer", "match"), capsys)
        assert code == 2, (path, err)
        assert data["error"]["kind"] == "refused_input"


def test_an_oversized_archive_member_is_refused_before_inflating(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from evalid.adapters import inspect_log

    monkeypatch.setattr(inspect_log, "MAX_MEMBER_BYTES", 4000)  # above header.json's size
    path = _archive(tmp_path, b" " * 5000 + b"[]")
    code, data, _ = _run(_compare(path, path, tmp_path, "--scorer", "match"), capsys)
    assert code == 2
    assert "summaries.json would inflate" in data["error"]["message"]


def test_an_unknown_compression_method_is_not_blamed_on_zstandard(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _archive(tmp_path, b"[]")
    data = bytearray(path.read_bytes())
    # Set the compression method (offset 8 of each local header, 10 of each central one) to 99.
    for signature, offset in ((b"PK\x03\x04", 8), (b"PK\x01\x02", 10)):
        at = data.find(signature)
        while at != -1:
            data[at + offset : at + offset + 2] = (99).to_bytes(2, "little")
            at = data.find(signature, at + 4)
    path.write_bytes(bytes(data))
    code, out, _ = _run(_compare(path, path, tmp_path, "--scorer", "match"), capsys)
    assert code == 2
    assert "method 99" in out["error"]["message"]
    assert "Zstandard" not in out["error"]["message"]


SECRET = "SECRET MODEL ANSWER " * 30


@pytest.mark.parametrize("field", ["value", "id"])
def test_refusals_never_repeat_free_text_from_the_log(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], field: str
) -> None:
    def edit(log: dict[str, Any]) -> None:
        if field == "value":
            log["samples"][0]["scores"]["match"]["value"] = SECRET
        else:
            log["samples"][0]["id"] = SECRET

    path = _edited_log(tmp_path, edit)
    code, data, _ = _run(_compare(path, path, tmp_path, "--scorer", "match"), capsys)
    assert code == 2
    assert "SECRET" not in json.dumps(data)


def test_a_jsonl_outcome_that_is_free_text_is_not_repeated(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = tmp_path / "bad.jsonl"
    bad.write_text(json.dumps({"case_id": "a", "outcome": SECRET}) + "\n", encoding="utf-8")
    code, data, _ = _run(_compare(bad, bad, tmp_path), capsys)
    assert code == 2
    assert "SECRET" not in json.dumps(data)


def test_a_sample_that_hit_a_limit_keeps_its_score(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Inspect scores a sample that hits a limit on its state at that point; only errored
    # samples go unscored. Dropping limit samples would hide the cases a candidate ran out on.
    def edit(log: dict[str, Any]) -> None:
        for sample in log["samples"][:3]:
            sample["limit"] = {"type": "token", "limit": 10.0}
            sample["scores"]["match"]["value"] = "I"
        log["samples"][3]["limit"] = {"type": "time", "limit": 5.0}
        del log["samples"][3]["scores"]

    path = _edited_log(tmp_path, edit)
    code, data, err = _run(_compare(path, path, tmp_path, "--scorer", "match"), capsys)
    assert code == 0, err
    summary = data["result"]["baseline"]
    assert summary["errors"] == 1  # the limit sample with no score
    assert summary["failures"] >= 3


@pytest.mark.parametrize(
    "ids", [(1, "1"), ("a", " a "), ("case-01", "case-01")], ids=["int-and-text", "spaces", "same"]
)
def test_a_repeated_sample_and_epoch_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], ids: tuple[object, object]
) -> None:
    def edit(log: dict[str, Any]) -> None:
        log["samples"][0]["id"], log["samples"][1]["id"] = ids

    path = _edited_log(tmp_path, edit)
    code, data, _ = _run(_compare(path, path, tmp_path, "--scorer", "match"), capsys)
    assert code == 2
    assert "more than once" in data["error"]["message"]


def test_jsonl_keeps_unicode_line_separators_inside_strings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [{"case_id": c, "outcome": "pass", "prompt": "x\u2028y\u0085z"} for c in "ab"]
    path = tmp_path / "u.jsonl"
    path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8"
    )
    code, data, err = _run(_compare(path, path, tmp_path), capsys)
    assert code == 0, err
    assert data["result"]["paired_count"] == 2


def test_a_mistyped_path_with_scorer_is_reported_as_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = _compare(tmp_path / "nope.json", INSPECT / "v2.json", tmp_path, "--scorer", "match")
    code, data, _ = _run(argv, capsys)
    assert code == 2
    assert "none of the files" not in data["error"]["message"]


def test_jsonl_classification_needs_a_prediction(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "k.jsonl"
    path.write_text('{"case_id": "a", "outcome": "pass", "expected": "x"}\n', encoding="utf-8")
    argv = ["classification", "compare", "--baseline", str(path), "--candidate", str(path)]
    argv += ["--task", "binary", "--classes", "x,y", "--positive", "x"]
    code, data, _ = _run([*argv, "--output", str(tmp_path / "k.md")], capsys)
    assert code == 2
    assert "predicted" in data["error"]["message"]


def test_means_pairs_mixed_formats_with_inspect_epochs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log = json.loads((INSPECT / "epochs-v1.json").read_text(encoding="utf-8"))
    # The candidate passes every case once; the baseline's two epochs are averaged per case.
    rows = [{"case_id": str(s["id"]), "outcome": "pass", "score": 1.0} for s in log["samples"]]
    rows = list({row["case_id"]: row for row in rows}.values())
    path = tmp_path / "same.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    argv = ["means", "--baseline", str(INSPECT / "epochs-v1.json"), "--candidate", str(path)]
    argv += ["--metric", "score", "--scorer", "match", "--output", str(tmp_path / "m.md")]
    code, data, err = _run(argv, capsys)
    assert code == 0, err
    result = data["result"]
    assert result["units"] == 12
    assert result["difference"] == pytest.approx(4 / 12)  # v1 fails 4 of its 12 cases
