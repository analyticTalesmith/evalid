"""Local-only runner for the repository's deterministic Promptfoo suite."""

import os
import shutil
import subprocess
from collections.abc import Mapping
from pathlib import Path


class PromptfooLocalRunner:
    def run(self, output: Path, project_root: Path) -> Path:
        node = shutil.which("node")
        entrypoint = project_root / "node_modules" / "promptfoo" / "dist" / "src" / "entrypoint.js"
        if node is None:
            raise RuntimeError(
                "Node.js is missing. Install the local runtime before running evals."
            )
        if not entrypoint.is_file():
            raise RuntimeError("Promptfoo is not installed. Run `npm ci` from the project root.")

        output_path = output if output.is_absolute() else project_root / output
        output_path.parent.mkdir(parents=True, exist_ok=True)
        environment = child_environment(os.environ, project_root)
        try:
            completed = subprocess.run(  # noqa: S603 - fixed argv list, no shell (DR-0042)
                [
                    node,
                    str(entrypoint),
                    "eval",
                    "--no-share",
                    "--no-write",
                    "--no-table",
                    "--output",
                    str(output_path),
                    "--config",
                    "evals/promptfooconfig.yaml",
                ],
                cwd=project_root,
                env=environment,
                check=False,
                timeout=300,
            )
        except subprocess.TimeoutExpired as error:
            raise RuntimeError(
                "Local Promptfoo run exceeded its five-minute time limit."
            ) from error
        if completed.returncode != 0:
            raise RuntimeError(f"Local Promptfoo run failed with exit code {completed.returncode}.")
        return output_path


# What Node, Promptfoo and the `uv run python` provider need to start (DR-0038). Anything else
# in the caller's shell, such as API keys, OTEL_* settings or PROMPTFOO_* overrides, stays out.
_ALLOWED = frozenset(
    {
        "PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "OS",
        "TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH",
        "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)",
        "COMMONPROGRAMFILES", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
        "LANG", "LANGUAGE", "TZ", "TERM", "NO_COLOR", "PYTHONUTF8", "PYTHONIOENCODING",
        "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
    }
)  # fmt: skip
_ALLOWED_PREFIXES = ("LC_", "UV_")


def child_environment(caller: Mapping[str, str], project_root: Path) -> dict[str, str]:
    """An allowlisted environment for the local Promptfoo run, with the runner's own
    settings: no telemetry, sharing, update checks or network for uv."""
    environment = {
        key: value
        for key, value in caller.items()
        if key.upper() in _ALLOWED or key.upper().startswith(_ALLOWED_PREFIXES)
    }
    environment.update(
        {
            "PROMPTFOO_DISABLE_TELEMETRY": "1",
            "PROMPTFOO_DISABLE_UPDATE": "1",
            "PROMPTFOO_DISABLE_SHARING": "1",
            "PROMPTFOO_DISABLE_WAL_MODE": "true",
            "PROMPTFOO_CONFIG_DIR": str(project_root / ".evalid" / "promptfoo"),
            "UV_OFFLINE": "1",
            "UV_NO_SYNC": "1",
            "UV_CACHE_DIR": str(project_root / ".evalid" / "uv-cache"),
            "UV_PYTHON_DOWNLOADS": "never",
        }
    )
    return environment
