"""The verdict badge and the pull-request comment, made from a saved `--json` result (DR-0046)."""

import json
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from typing import Any

import pytest

from evalid import cli
from evalid.adapters.share_outputs import VERDICT_COLORS, contrast_ratio

ROOT = Path(__file__).resolve().parents[1]
GETTING_STARTED = ROOT / "examples" / "getting-started"
MEANS = ROOT / "examples" / "means"
SVG = "{http://www.w3.org/2000/svg}"


def _run(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    try:
        code = cli.main(argv)
    except SystemExit as exit_:
        code = exit_.code if isinstance(exit_.code, int) else 2
    out, err = capsys.readouterr()
    return code, out, err


def _compare_result(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Path:
    target = tmp_path / "compare.json"
    argv = ["compare", "--baseline", str(GETTING_STARTED / "results-v1.json")]
    argv += ["--candidate", str(GETTING_STARTED / "results-v2.json")]
    argv += ["--output", str(tmp_path / "compare.md"), "--json", str(target)]
    assert _run(argv, capsys)[0] == 0
    return target


def _means_result(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Path:
    target = tmp_path / "means.json"
    argv = ["means", "--baseline", str(MEANS / "baseline.json")]
    argv += ["--candidate", str(MEANS / "candidate.json"), "--metric", "score"]
    argv += ["--output", str(tmp_path / "means.md"), "--json", str(target)]
    assert _run(argv, capsys)[0] == 0
    return target


def _envelope(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, data: object) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_text_badge_for_a_paired_comparison(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _compare_result(tmp_path, capsys)
    interval = _envelope(result)["result"]["decision"]["interval"]
    badge = tmp_path / "badge.txt"
    argv = ["badge", "--result", str(result), "--format", "text", "--output", str(badge)]
    assert _run(argv, capsys)[0] == 0
    lower, upper = interval["lower"] * 100, interval["upper"] * 100
    assert badge.read_text(encoding="utf-8") == (
        f"evalid  improved  +23.3 pts [{lower:+.1f}, {upper:+.1f}]  n=60 paired\n"
    )


def test_svg_badge_is_well_formed_and_accessible(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _compare_result(tmp_path, capsys)
    badge = tmp_path / "badge.svg"
    assert _run(["badge", "--result", str(result), "--output", str(badge)], capsys)[0] == 0
    root = ElementTree.fromstring(badge.read_text(encoding="utf-8"))  # noqa: S314 - our own output
    assert root.tag == f"{SVG}svg"
    assert root.get("role") == "img"
    label = root.get("aria-label") or ""
    assert label.startswith("evalid: improved, +23.3 pts")
    title = root.find(f"{SVG}title")
    assert title is not None
    assert "95% interval" in (title.text or "")
    texts = " ".join("".join(t.itertext()) for t in root.iter(f"{SVG}text"))
    assert "improved · +23.3 pts" in texts
    bold = root.find(f".//{SVG}tspan")
    assert bold is not None and bold.text == "improved"
    fills = {rect.get("fill") for rect in root.iter(f"{SVG}rect")}
    assert VERDICT_COLORS["improved"] in fills


def test_every_verdict_color_meets_wcag_aa_with_white_text() -> None:
    assert set(VERDICT_COLORS) == {"improved", "equivalent", "not_worse", "inconclusive", "worse"}
    for verdict, color in VERDICT_COLORS.items():
        assert contrast_ratio(color, "#ffffff") >= 4.5, verdict
    assert contrast_ratio("#ffffff", "#000000") == pytest.approx(21.0)


def test_badge_for_means_uses_the_metric_and_its_units(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _means_result(tmp_path, capsys)
    data = _envelope(result)["result"]
    badge = tmp_path / "badge.txt"
    argv = ["badge", "--result", str(result), "--format", "text", "--output", str(badge)]
    assert _run(argv, capsys)[0] == 0
    text = badge.read_text(encoding="utf-8")
    assert text.startswith(f"evalid  improved  {data['difference']:+.4f} score [")
    assert text.endswith("n=59 paired\n")


def test_svg_escapes_text_from_the_data(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = _envelope(_means_result(tmp_path, capsys))
    data["result"]["metric"] = '<script>alert("x")</script> & "more"'
    crafted = _write(tmp_path / "crafted.json", data)
    badge = tmp_path / "badge.svg"
    assert _run(["badge", "--result", str(crafted), "--output", str(badge)], capsys)[0] == 0
    svg = badge.read_text(encoding="utf-8")
    assert "<script>" not in svg
    root = ElementTree.fromstring(svg)  # noqa: S314 - our own output
    texts = " ".join("".join(t.itertext()) for t in root.iter(f"{SVG}text"))
    assert '<script>alert("x")</script>' in texts


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"verdict": None}, "no verdict"),
        ({"schema": "evalid.result.v9"}, "evalid.result.v2"),
        ({"verdict": "great"}, "verdict"),
        ({"error": {"kind": "refused_input", "message": "x"}}, "failed"),
    ],
)
def test_a_badge_needs_a_directional_result(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], change: dict[str, object], message: str
) -> None:
    data = _envelope(_compare_result(tmp_path, capsys))
    data.update(change)
    crafted = _write(tmp_path / "crafted.json", data)
    badge = tmp_path / "badge.svg"
    code, _, err = _run(["badge", "--result", str(crafted), "--output", str(badge)], capsys)
    assert code == 2
    assert message in err
    assert not badge.exists()


def test_malformed_results_are_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for name, text in [("a.json", "not json"), ("b.json", "[1, 2]"), ("c.json", '{"schema": 1}')]:
        source = tmp_path / name
        source.write_text(text, encoding="utf-8")
        for command in ("badge", "comment"):
            argv = [command, "--result", str(source), "--output", str(tmp_path / "out")]
            code, _, err = _run(argv, capsys)
            assert code == 2, (command, name)
            assert "evalid:" in err


def test_the_badge_never_replaces_its_result(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _compare_result(tmp_path, capsys)
    before = result.read_bytes()
    assert _run(["badge", "--result", str(result), "--output", str(result)], capsys)[0] == 2
    assert result.read_bytes() == before


def test_comment_leads_with_the_verdict_and_reading(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    result = _compare_result(tmp_path, capsys)
    data = _envelope(result)
    comment = tmp_path / "comment.md"
    assert _run(["comment", "--result", str(result), "--output", str(comment)], capsys)[0] == 0
    text = comment.read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines[0] == "<!-- evalid:comment -->"
    assert lines[1] == "### Evalid: **improved**"
    assert "+23.3 pts" in text
    assert "60 paired cases" in text
    assert "95% interval" in text
    assert f"**Decision:** {data['result']['decision']['explanation']}" in text
    assert "evalid.result.v2" in text


def test_comment_for_a_result_without_a_verdict_lists_its_readings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "anova.json"
    argv = ["anova", "--data", str(ROOT / "examples" / "anova" / "scores.csv")]
    for group in ("baseline", "friendly", "structured", "terse"):
        argv += ["--group", group]
    argv += ["--metric", "quality score", "--output", str(tmp_path / "a.md"), "--json", str(target)]
    assert _run(argv, capsys)[0] == 0
    comment = tmp_path / "comment.md"
    assert _run(["comment", "--result", str(target), "--output", str(comment)], capsys)[0] == 0
    text = comment.read_text(encoding="utf-8")
    assert "### Evalid: no directional verdict" in text
    assert "η²" in text


def test_comment_neutralizes_html_mentions_and_table_breaks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _envelope(_compare_result(tmp_path, capsys))
    data["result"]["decision"]["explanation"] = "<img src=x onerror=alert(1)> ping @everyone"
    data["readings"] = [{"headline": "a | b", "means": "@team", "does_not_mean": "<b>x</b>"}]
    crafted = _write(tmp_path / "crafted.json", data)
    comment = tmp_path / "comment.md"
    assert _run(["comment", "--result", str(crafted), "--output", str(comment)], capsys)[0] == 0
    text = comment.read_text(encoding="utf-8")
    assert "<img" not in text
    assert "@everyone" not in text
    assert "&lt;img" in text
    assert "<b>" not in text
    assert "&#64;team" in text


def test_comment_for_a_gate_names_the_consumer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    (tmp_path / ".git").mkdir()
    for name in ("results-v1.json", "results-v2.json"):
        (tmp_path / name).write_bytes((GETTING_STARTED / name).read_bytes())
    config = tmp_path / "eval-gate.toml"
    config.write_text(
        'name = "support <bot>"\n[gate]\nbaseline = "results-v1.json"\n'
        'candidate = "results-v2.json"\nmargin = 0.05\nreport = "out/report.md"\n'
        'summary = "out/summary.json"\n',
        encoding="utf-8",
    )
    target = tmp_path / "gate.json"
    assert _run(["gate", "--config", str(config), "--json", str(target)], capsys)[0] == 0
    comment = tmp_path / "comment.md"
    assert _run(["comment", "--result", str(target), "--output", str(comment)], capsys)[0] == 0
    text = comment.read_text(encoding="utf-8")
    assert "support &lt;bot&gt;" in text
    assert "Gate result: passed" in text
    badge = tmp_path / "badge.txt"
    argv = ["badge", "--result", str(target), "--format", "text", "--output", str(badge)]
    assert _run(argv, capsys)[0] == 0
    assert badge.read_text(encoding="utf-8").startswith("evalid  improved  +23.3 pts")
