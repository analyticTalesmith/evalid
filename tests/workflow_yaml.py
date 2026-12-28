# pyright: basic
"""Typed loader for workflow YAML (PyYAML ships without type information)."""

from pathlib import Path
from typing import cast

import yaml


def load_workflow(path: Path) -> dict[str, object]:
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    workflow = cast(dict[object, object], document)
    # YAML 1.1 reads the bare key `on` as the boolean True; normalise it for tests.
    if True in workflow:
        workflow["on"] = workflow.pop(True)
    return {str(key): value for key, value in workflow.items()}


def mapping(value: object) -> dict[str, object]:
    """Narrow a YAML mapping to string keys, failing the test if it is not one."""
    assert isinstance(value, dict), f"expected a mapping, got {type(value).__name__}"
    return {str(key): item for key, item in value.items()}


def sequence(value: object) -> list[object]:
    assert isinstance(value, list), f"expected a list, got {type(value).__name__}"
    return list(value)


def load_yaml_list(path: Path) -> list[object]:
    """Load a YAML document whose top level is a list, such as a Promptfoo tests file."""
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(document, list)
    return list(cast(list[object], document))
