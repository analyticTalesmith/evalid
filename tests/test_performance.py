"""Performance for a local release (DR-0040): the same answers, sooner.

Timing bounds here are generous (several times the measured time) so a slow machine does not
fail them; each guards against a regression of an order of magnitude, as the audit found."""

import subprocess
import sys
import time
from pathlib import Path

import pytest

from evalid.statistics.categorical import (
    cramers_v_interval,
    freeman_halton,
    noncentral_chi2_cdf,
)

ROOT = Path(__file__).parents[1]


# --- M8: the noncentral chi-square CDF -----------------------------------------------------


@pytest.mark.parametrize(
    ("value", "df", "ncp"),
    [
        (3.0, 1, 0.5),
        (12.0, 4, 6.0),
        (40.0, 9, 25.0),
        (950.0, 4, 1_000.0),
        (10_300.0, 6, 10_000.0),
        (99_000.0, 4, 100_000.0),
        (1e-3, 2, 3.0),
        (500.0, 30, 2.0),
    ],
)
def test_noncentral_chi2_cdf_matches_scipy(value: float, df: int, ncp: float) -> None:
    stats = pytest.importorskip("scipy.stats")
    assert noncentral_chi2_cdf(value, df, ncp) == pytest.approx(
        float(stats.ncx2.cdf(value, df, ncp)), abs=1e-10
    )


@pytest.mark.parametrize(("value", "expected"), [(float("inf"), 1.0), (0.0, 0.0), (-1.0, 0.0)])
def test_noncentral_chi2_cdf_at_the_ends(value: float, expected: float) -> None:
    assert noncentral_chi2_cdf(value, 4, 10.0) == expected


def test_cramers_v_interval_is_fast_on_a_large_table() -> None:
    """Was about 21 s at X^2 = 100,000 (the local release audit, M8)."""
    started = time.perf_counter()
    lower, upper = cramers_v_interval(100_000.0, 4, 1_000_000, 3, 0.90)
    assert time.perf_counter() - started < 2.0
    # The values the slower full-series sum gave, to 1e-9.
    assert lower == pytest.approx(0.22244484325150451, abs=1e-9)
    assert upper == pytest.approx(0.22477098848099242, abs=1e-9)


# --- S3: the exact test ---------------------------------------------------------------------

AGRESTI = [[1, 2, 1, 0], [3, 3, 6, 1], [10, 10, 14, 9], [6, 7, 12, 11]]
SMALL = [[3, 1, 0], [1, 4, 2], [0, 2, 5]]


@pytest.mark.parametrize(
    ("table", "needed", "p"),
    # The least budget each table needed before the speed-up, and the p-value it gave.
    [(SMALL, 286, 0.046550345079756944), (AGRESTI, 1_313_257, 0.7826849389663263)],
)
def test_the_exact_test_falls_back_for_exactly_the_same_tables(
    table: list[list[int]], needed: int, p: float
) -> None:
    assert freeman_halton(table, needed - 1) is None
    assert freeman_halton(table, needed) == pytest.approx(p, rel=1e-12)


# --- S1: startup ----------------------------------------------------------------------------


def _loaded_after(code: str) -> set[str]:
    probe = f"{code}\nimport sys\nprint('\\n'.join(sorted(sys.modules)))"
    result = subprocess.run(
        [sys.executable, "-c", probe], capture_output=True, text=True, check=False, cwd=ROOT
    )
    # An import that fails prints nothing, which would pass every "not loaded" check.
    assert result.returncode == 0, result.stderr
    return set(result.stdout.split())


def test_importing_the_cli_loads_no_adapter_or_service() -> None:
    loaded = _loaded_after("import evalid.cli")
    heavy = {
        name for name in loaded if name.startswith(("evalid.adapters.", "evalid.application."))
    }
    assert heavy == set()
    assert "importlib.metadata" not in loaded


def test_a_command_loads_only_its_own_adapters(tmp_path: Path) -> None:
    from promptfoo_fixtures import outcome_rows, write_export

    base = write_export(tmp_path / "b.json", outcome_rows([True] * 10))
    cand = write_export(tmp_path / "c.json", outcome_rows([True] * 10))
    run = (
        "from evalid.cli import main\n"
        f"main(['compare', '--baseline', {str(base)!r}, '--candidate', {str(cand)!r}, "
        f"'--output', {str(tmp_path / 'r.md')!r}])"
    )
    loaded = _loaded_after(run)
    assert "evalid.adapters.markdown_report" in loaded
    adapters = {name for name in loaded if name.startswith("evalid.adapters.")}
    # What `compare` on Promptfoo exports needs: the format dispatcher (DR-0047), the
    # Promptfoo reader, its report writer and their helpers; not the JSONL or Inspect readers.
    assert adapters == {
        "evalid.adapters.markdown_report",
        "evalid.adapters.markdown_text",
        "evalid.adapters.promptfoo_json",
        "evalid.adapters.report_text",
        "evalid.adapters.run_formats",
    }


# --- S7: the same bytes on every OS ---------------------------------------------------------


def test_reports_have_lf_line_endings_on_every_os(tmp_path: Path) -> None:
    from evalid.cli import main
    from promptfoo_fixtures import outcome_rows, write_export

    base = write_export(tmp_path / "b.json", outcome_rows([True] * 10))
    cand = write_export(tmp_path / "c.json", outcome_rows([True] * 9 + [False]))
    report = tmp_path / "r.md"
    assert (
        main(
            ["compare", "--baseline", str(base), "--candidate", str(cand), "--output", str(report)]
        )
        == 0
    )
    data = report.read_bytes()
    assert b"\n" in data and b"\r\n" not in data


def test_every_report_writer_uses_the_shared_writer() -> None:
    adapters = ROOT / "src" / "evalid" / "adapters"
    direct = [
        path.name
        for path in adapters.glob("markdown_*.py")
        if path.name != "markdown_text.py" and "write_text(" in path.read_text(encoding="utf-8")
    ]
    assert direct == []


@pytest.mark.parametrize(
    ("encoding", "expected"),
    [
        ("utf-8", "ρ² ≥ 0.5"),
        ("cp1252", "\\u03c1² \\u2265 0.5"),
        ("ascii", "\\u03c1\\xb2 \\u2265 0.5"),
    ],
)
def test_console_output_escapes_only_what_the_stream_cannot_show(
    encoding: str, expected: str
) -> None:
    import io

    from evalid.cli import _say  # pyright: ignore[reportPrivateUsage]

    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding=encoding, newline="\n")
    _say("ρ² ≥ 0.5", stream)
    stream.flush()
    assert raw.getvalue().decode(encoding) == expected + "\n"
