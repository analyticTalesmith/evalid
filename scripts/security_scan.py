"""Run the static security scans that are not part of every lint (DR-0042).

ruff's security rules (``S``, flake8-bandit) run with every ``ruff check``. This script runs
the heavier scanners through ``uvx``, so no scanner becomes a project dependency. Each tool's
own version is pinned; its dependencies resolve when it runs, and npm is whatever is on PATH.

- Semgrep: Python, TypeScript, secrets and GitHub Actions rule packs, metrics off;
- zizmor: GitHub Actions workflows, auditor persona, offline audits only (the online audits
  need a GitHub token);
- pip-audit: every locked Python package, all groups and extras, strict, so a package it
  cannot audit is a failure;
- npm audit: both locked npm trees, the root one that runs Promptfoo and the labelling page.

No source code leaves the machine. Semgrep downloads its rules; pip-audit sends the locked
package names and versions to PyPI, and npm audit the npm dependency tree to the npm
registry. Semgrep's
native build is blocked by Windows Smart App Control on the development machine, so run this
from WSL or Linux. Exits 1 when any scanner reports a finding or fails to run.
"""

import json
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEMGREP = "semgrep==1.190.0"
ZIZMOR = "zizmor==1.33.1"
PIP_AUDIT = "pip-audit==2.10.1"
SEMGREP_PACKS = ("p/python", "p/security-audit", "p/secrets", "p/typescript", "p/github-actions")


def _run(args: Sequence[str], cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed argv list, no shell (DR-0042)
        list(args), cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=False
    )


def _tool(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        sys.exit(f"{name} is not on PATH.")
    return path


def semgrep(work: Path) -> bool:
    output = work / "semgrep.json"
    configs = [item for pack in SEMGREP_PACKS for item in ("--config", pack)]
    result = _run(
        [
            _tool("uvx"),
            SEMGREP.replace("==", "@"),
            "scan",
            "--metrics=off",
            "--disable-version-check",
            *configs,
            "--json",
            "--output",
            str(output),
        ]
    )
    if not output.is_file():
        print(result.stderr[-2000:])
        return False
    report = json.loads(output.read_text(encoding="utf-8"))
    scanned = len(report.get("paths", {}).get("scanned", []))
    print(f"  {scanned} files scanned, {len(report['results'])} findings")
    if not scanned:
        return False
    for finding in report["results"]:
        print(f"  {finding['path']}:{finding['start']['line']} {finding['check_id']}")
    for error in report["errors"]:
        print(f"  error: {error.get('message', error)}")
    return not report["results"] and not report["errors"]


def zizmor() -> bool:
    result = _run(
        [
            _tool("uvx"),
            ZIZMOR.replace("==", "@"),
            "--offline",
            "--persona",
            "auditor",
            ".github/workflows",
        ]
    )
    print("  " + (result.stdout.strip() or result.stderr.strip()).replace("\n", "\n  "))
    return result.returncode == 0


def pip_audit(work: Path) -> bool:
    requirements = work / "requirements.txt"
    exported = _run(
        [
            _tool("uv"),
            "export",
            "--frozen",
            "--all-groups",
            "--all-extras",
            "--no-hashes",
            "--no-emit-project",
            "--output-file",
            str(requirements),
        ]
    )
    if exported.returncode != 0:
        print(exported.stderr[-2000:])
        return False
    result = _run(
        [
            _tool("uvx"),
            PIP_AUDIT.replace("==", "@"),
            "--requirement",
            str(requirements),
            "--disable-pip",
            "--strict",
            "--no-deps",
            "--progress-spinner",
            "off",
        ]
    )
    summary = (result.stdout.strip() + "\n" + result.stderr.strip()).strip()
    print("  " + summary.replace("\n", "\n  "))
    return result.returncode == 0


def npm_audit() -> bool:
    clean = True
    for tree in (ROOT, ROOT / "labelling-ui"):
        result = _run([_tool("npm"), "audit"], cwd=tree)
        name = tree.relative_to(ROOT).as_posix() if tree != ROOT else "root"
        output = (result.stdout.strip() or result.stderr.strip()).replace("\n", "\n    ")
        print(f"  {name}: {output}")
        clean = clean and result.returncode == 0
    return clean


def main() -> int:
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        scans = {
            "semgrep": lambda: semgrep(work),
            "zizmor": zizmor,
            "pip-audit": lambda: pip_audit(work),
            "npm audit": npm_audit,
        }
        results: dict[str, bool] = {}
        for name, scan in scans.items():
            print(f"== {name}", flush=True)
            results[name] = scan()
    for name, clean in results.items():
        print(f"{name}: {'clean' if clean else 'FINDINGS OR FAILURE'}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
