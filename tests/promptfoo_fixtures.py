"""Builders for synthetic Promptfoo v3 exports used across tests.

Rows carry planted private prompt and response text so tests can assert it never
reaches a report.
"""

import json
from pathlib import Path

PRIVATE_PROMPT = "PRIVATE_PROMPT_9f27"
PRIVATE_RESPONSE = "PRIVATE_RESPONSE_b81a"


def write_export(path: Path, rows: list[dict[str, object]]) -> Path:
    path.write_text(
        json.dumps({"evalId": "local-eval", "results": {"version": 3, "results": rows}}),
        encoding="utf-8",
    )
    return path


def row(
    case_id: str,
    *,
    passed: bool,
    score: float | None = None,
    error: bool = False,
    tags: list[str] | None = None,
    prompt_index: int = 0,
    provider: str = "local-fake",
    metadata: dict[str, object] | None = None,
) -> dict[str, object]:
    case_metadata: dict[str, object] = {"case_id": case_id}
    if tags is not None:
        case_metadata["tags"] = tags
    if metadata:
        case_metadata.update(metadata)
    result: dict[str, object] = {
        "testCase": {"metadata": case_metadata, "vars": {"prompt": PRIVATE_PROMPT}},
        "promptIdx": prompt_index,
        "promptId": f"prompt-{prompt_index}",
        "provider": {"id": provider},
        "success": passed,
        "score": score,
        "response": {"output": PRIVATE_RESPONSE},
    }
    if error:
        result["failureReason"] = "provider_error"
    return result


def outcome_rows(passes: list[bool], prefix: str = "case") -> list[dict[str, object]]:
    return [row(f"{prefix}-{index}", passed=passed) for index, passed in enumerate(passes)]
