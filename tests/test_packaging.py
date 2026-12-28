"""Packaging for a local release (DR-0039): what an installed copy needs that a checkout
hides, and exit codes CI can tell apart."""

import importlib.metadata
import sys
import tomllib
from pathlib import Path

import pytest

from evalid import cli, composition
from evalid.cli import main
from promptfoo_fixtures import outcome_rows, write_export

ROOT = Path(__file__).parents[1]
PYPROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def _exports(tmp_path: Path) -> list[str]:
    base = write_export(tmp_path / "b.json", outcome_rows([True] * 10))
    cand = write_export(tmp_path / "c.json", outcome_rows([True] * 10))
    return ["--baseline", str(base), "--candidate", str(cand), "--output", str(tmp_path / "r.md")]


# --- Exit codes ----------------------------------------------------------------------------


def test_version_prints_the_installed_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        main(["--version"])
    assert stop.value.code == 0
    expected = importlib.metadata.version("evalid")
    assert capsys.readouterr().out.strip() == f"evalid {expected}"


def test_an_unexpected_error_exits_3_without_echoing_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_: object) -> int:
        raise KeyError("case text that must not be printed")

    monkeypatch.setattr(cli, "_compare_runs", broken)
    assert main(["compare", *_exports(tmp_path)]) == 3
    err = capsys.readouterr().err
    assert "internal error" in err and "KeyError" in err
    assert "must not be printed" not in err


def test_an_interrupt_exits_130(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupted(_: object) -> int:
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "_compare_runs", interrupted)
    assert main(["compare", *_exports(tmp_path)]) == 130
    assert "Interrupted" in capsys.readouterr().err


def test_a_refused_input_still_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    missing = tmp_path / "missing.json"
    args = ["compare", "--baseline", str(missing), "--candidate", str(missing)]
    assert main([*args, "--output", str(tmp_path / "r.md")]) == 2


def test_the_exit_codes_are_documented() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for code in ("| 0 |", "| 1 |", "| 2 |", "| 3 |", "| 130 |"):
        assert code in readme


# --- Labelling page -------------------------------------------------------------------------


def test_label_refuses_to_start_without_its_page(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("fastapi")
    monkeypatch.setattr(composition, "LABELLING_WEB", tmp_path / "no-page")

    def never_serve(*_: object) -> None:
        raise AssertionError("the server started without its page")

    monkeypatch.setattr(cli, "serve_labelling", never_serve)
    cases = ROOT / "examples" / "labelling" / "cases.csv"
    args = ["label", "--cases", str(cases), "--ratings", str(tmp_path / "r.csv")]
    assert main([*args, "--labels", "fail,pass"]) == 2
    assert "npm run build" in capsys.readouterr().err


def test_the_wheel_ships_the_labelling_page() -> None:
    wheel = PYPROJECT["tool"]["hatch"]["build"]["targets"]["wheel"]
    assert "src/evalid/adapters/labelling_web/**" in wheel["artifacts"]
    hooks = PYPROJECT["tool"]["hatch"]["build"]["hooks"]["custom"]
    assert hooks["path"] == "hatch_build.py"


def test_the_build_hook_refuses_a_wheel_without_the_page(tmp_path: Path) -> None:
    sys.path.insert(0, str(ROOT))
    try:
        from hatch_build import missing_page  # type: ignore[import-not-found]
    finally:
        sys.path.remove(str(ROOT))
    assert missing_page(tmp_path) is not None
    page = tmp_path / "src" / "evalid" / "adapters" / "labelling_web"
    page.mkdir(parents=True)
    (page / "index.html").write_text("<!doctype html>", encoding="utf-8")
    assert missing_page(tmp_path) is None


@pytest.mark.parametrize(
    ("target", "version", "checked"),
    [
        ("wheel", "standard", True),
        ("sdist", "standard", True),
        # `uv sync` installs the checkout editable; a fresh clone has no page yet, and
        # `label` refuses at run time instead (review of DR-0039).
        ("wheel", "editable", False),
    ],
)
def test_the_build_hook_checks_only_what_ships(target: str, version: str, checked: bool) -> None:
    sys.path.insert(0, str(ROOT))
    try:
        from hatch_build import ships_the_page  # type: ignore[import-not-found]
    finally:
        sys.path.remove(str(ROOT))
    assert ships_the_page(target, version) is checked


def test_missing_extra_messages_work_for_a_wheel_install() -> None:
    assert 'pip install "evalid[labelling]"' in composition.LABELLING_EXTRA
    assert "uv sync --extra labelling" in composition.LABELLING_EXTRA


# --- Dependencies and the sdist -------------------------------------------------------------


def test_the_core_install_has_no_dependencies() -> None:
    assert PYPROJECT["project"]["dependencies"] == []


def test_every_extra_has_an_upper_bound() -> None:
    extras = PYPROJECT["project"]["optional-dependencies"]
    assert set(extras) >= {"labelling", "demo"}
    assert any("opentelemetry-sdk" in item for item in extras["demo"])
    for items in extras.values():
        for item in items:
            assert "<" in item, item


def test_the_demo_explains_how_to_install_its_extra(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in list(sys.modules):
        if name.startswith(("opentelemetry", "evalid.telemetry", "evalid.gateway")):
            monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, "opentelemetry", None)
    from evalid import bootstrap

    with pytest.raises(SystemExit) as stop:
        bootstrap.main()
    assert stop.value.code == 2
    assert "evalid[demo]" in capsys.readouterr().err


def test_the_sdist_lists_what_it_includes() -> None:
    sdist = PYPROJECT["tool"]["hatch"]["build"]["targets"]["sdist"]
    include = set(sdist["include"])
    assert {"/src/", "/hatch_build.py", "/README.md", "/CHANGELOG.md"} <= include
    # The tests read examples, evals and docs that the sdist leaves out, so they stay out too.
    assert "/tests/" not in include
    # Anchored: a bare name matches at every depth, which pulled in docs/README.md.
    assert all(item.startswith("/") for item in include)


def test_run_says_it_is_a_repository_command(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["run", "--help"])
    assert "checkout of the repository" in " ".join(capsys.readouterr().out.split())
