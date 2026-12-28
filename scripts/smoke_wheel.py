"""Build the wheel and sdist, install the wheel in a fresh environment, and run it (DR-0039).

Run from the repository root after building the labelling page:

    uv run python scripts/smoke_wheel.py

It works offline from uv's cache and leaves nothing behind. Exit 0 means every check passed.
"""

import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = "evalid/adapters/labelling_web/index.html"
SDIST_LIMIT = 400
SDIST_FORBIDDEN = ("/evidence/", "/docs/", "/examples/", "/.hypothesis/", "/node_modules/")


def _run(args: Sequence[str | Path], *, expect: int | None = 0, stdout_only: bool = False) -> str:
    """Run a command; `expect=None` accepts any failing exit code (another tool's own code)."""
    result = subprocess.run(  # noqa: S603 - fixed argv list, no shell (DR-0042)
        [str(arg) for arg in args], capture_output=True, text=True, encoding="utf-8"
    )
    failed_as_expected = expect is None and result.returncode != 0
    if result.returncode != expect and not failed_as_expected:
        raise SystemExit(
            f"FAILED (exit {result.returncode}, expected "
            f"{'a failing exit' if expect is None else expect}): {' '.join(map(str, args))}\n"
            f"{result.stdout}\n{result.stderr}"
        )
    return result.stdout if stdout_only else result.stdout + result.stderr


def _check(label: str, condition: bool, detail: str = "") -> None:
    print(f"{'ok  ' if condition else 'FAIL'} {label}{f': {detail}' if detail else ''}")
    if not condition:
        raise SystemExit(1)


def _export(path: Path, passes: list[bool]) -> Path:
    rows = [
        {
            "testCase": {"metadata": {"case_id": f"case-{i}"}},
            "success": passed,
            "score": 1.0 if passed else 0.0,
            "gradingResult": {"pass": passed, "score": 1.0 if passed else 0.0},
        }
        for i, passed in enumerate(passes)
    ]
    payload = {"evalId": "smoke", "results": {"version": 3, "results": rows}}
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _fresh_clone(work: Path) -> Path:
    """The tracked files only, as a fresh clone has them: no built labelling page."""
    clone = work / "clone"
    listed = subprocess.run(
        ["git", "ls-files", "-z"],  # noqa: S607 - dev script runs git from PATH (DR-0042)
        cwd=ROOT,
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    for name in filter(None, listed.split("\0")):
        source = ROOT / name
        if source.is_file():
            target = clone / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    return clone


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="evalid-smoke-") as folder:
        work = Path(folder)
        dist = work / "dist"
        _run(["uv", "build", "--offline", "--out-dir", dist, ROOT])
        wheel = next(dist.glob("*.whl"))
        sdist = next(dist.glob("*.tar.gz"))

        names = zipfile.ZipFile(wheel).namelist()
        _check("wheel carries the labelling page", PAGE in names)
        _check("wheel carries no tests", not any(n.startswith("tests/") for n in names))

        with tarfile.open(sdist) as archive:
            members = archive.getnames()
        _check("sdist is small", len(members) <= SDIST_LIMIT, f"{len(members)} files")
        stray = [m for m in members if any(part in f"/{m}" for part in SDIST_FORBIDDEN)]
        _check("sdist leaves out evidence, docs, examples, caches", not stray, ", ".join(stray[:3]))
        _check("sdist carries the labelling page", any(m.endswith(PAGE) for m in members))

        venv = work / "venv"
        _run(["uv", "venv", "--offline", "--quiet", "--python", sys.executable, venv])
        python = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        _run(["uv", "pip", "install", "--offline", "--quiet", "--python", venv, wheel])
        console = [python, "-c", "import sys; from evalid.cli import main; sys.exit(main())"]

        metadata = "import importlib.metadata as m; print(m.version('evalid'))"
        version = _run([python, "-c", metadata])
        shown = _run([*console, "--version"])
        _check("--version matches the metadata", version.strip() in shown, shown.strip())
        _check("--help lists the commands", "classification" in _run([*console, "--help"]))

        freeze = ["uv", "pip", "freeze", "--python", venv]
        installed = _run(freeze, stdout_only=True).strip().splitlines()
        _check(
            "the core install has no dependencies",
            len(installed) == 1 and installed[0].startswith("evalid"),
            f"{len(installed)} package(s) installed",
        )

        base = _export(work / "b.json", [True] * 20)
        cand = _export(work / "c.json", [True] * 19 + [False])
        report = work / "report.md"
        _run([*console, "compare", "--baseline", base, "--candidate", cand, "--output", report])
        _check("compare writes a report", report.read_text(encoding="utf-8").startswith("# "))

        missing = work / "none.json"
        refused = _run([*console, "compare", "--baseline", missing, "--candidate", cand], expect=2)
        _check("a missing input exits 2", "evalid:" in refused)

        demo = _run([python, "-c", "from evalid.bootstrap import main; main()"], expect=2)
        _check("the demo names its extra", "evalid[demo]" in demo)

        inside = PAGE.removeprefix("evalid/")
        probe = (
            f"import importlib.resources as r; print((r.files('evalid') / {inside!r}).is_file())"
        )
        page = _run([python, "-c", probe])
        _check("the installed page is in place", page.strip() == "True")
        clone = _fresh_clone(work)
        _check("a fresh clone has no built page", not (clone / "src" / PAGE).exists())
        editable = work / "editable"
        _run(["uv", "venv", "--offline", "--quiet", "--python", sys.executable, editable])
        _run(["uv", "pip", "install", "--offline", "--quiet", "--python", editable, "-e", clone])
        _check("an editable install works without the page (uv sync)", True)
        # The exit code here is uv's, not ours: uv 0.12 returns 2 and uv 0.13 returns 1.
        refusal = _run(
            ["uv", "build", "--offline", "--wheel", "--out-dir", work / "no-page", clone],
            expect=None,
        )
        _check("a wheel build without the page is refused", "has not been built" in refusal)
    print("All smoke checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
