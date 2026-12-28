"""The advise examples print exactly what their README shows (DR-0031)."""

import re
import shlex
from pathlib import Path

import pytest

from evalid.cli import main

README = Path(__file__).parents[1] / "examples" / "advise" / "README.md"
EXAMPLE = re.compile(r"```\nuv run evalid (advise[^\n]*)\n```\n\n```text\n(.*?)```", re.S)


def test_readme_outputs_match_the_command(capsys: pytest.CaptureFixture[str]) -> None:
    examples = EXAMPLE.findall(README.read_text(encoding="utf-8"))
    assert len(examples) == 6
    for command, expected in examples:
        assert main(shlex.split(command)) == 0
        assert capsys.readouterr().out == expected, command
