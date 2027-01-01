"""A local MCP server over stdio: JSON-RPC 2.0, one tool per command (DR-0045).

Each tool call runs the command with `--json -` and returns its `evalid.result.v2` envelope
(DR-0044) as both text and structured content. The server writes nothing but protocol
messages to its output stream.
"""

import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Literal, TextIO, cast

from evalid.adapters.json_results import error_envelope

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
"""Supported MCP protocol versions, newest first."""

Kind = Literal["string", "number", "integer", "boolean", "array"]

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


@dataclass(frozen=True, slots=True)
class ToolArgument:
    name: str
    option: str | None
    """The command-line option, or None for a positional argument."""
    kind: Kind
    required: bool
    description: str
    choices: tuple[str, ...] = ()
    items: Literal["string", "number"] = "string"
    """The type of an array's items."""


@dataclass(frozen=True, slots=True)
class Tool:
    name: str
    command: tuple[str, ...]
    """The command words, for example ("classification", "compare")."""
    description: str
    arguments: tuple[ToolArgument, ...]
    one_of: tuple[tuple[str, ...], ...] = ()
    """Groups of arguments of which exactly one must be given."""

    def input_schema(self) -> dict[str, Any]:
        properties: dict[str, Any] = {}
        for argument in self.arguments:
            schema: dict[str, Any] = {"type": argument.kind, "description": argument.description}
            if argument.kind == "array":
                schema["items"] = {"type": argument.items}
                if argument.required:
                    schema["minItems"] = 1
            if argument.choices:
                schema["enum"] = list(argument.choices)
            properties[argument.name] = schema
        schema: dict[str, Any] = {
            "type": "object",
            "properties": properties,
            "required": [a.name for a in self.arguments if a.required],
            "additionalProperties": False,
        }
        if self.one_of:
            schema["allOf"] = [
                {"oneOf": [{"required": [name]} for name in group]} for group in self.one_of
            ]
        return schema


Runner = Callable[[list[str]], tuple[int, str]]
"""Runs a command line with `--json -` and returns its exit code and the JSON it printed."""


class InvalidParams(ValueError):
    """The request names an unknown tool or gives arguments the tool does not accept."""


def arguments_to_argv(tool: Tool, arguments: Mapping[str, object]) -> list[str]:
    """Check the arguments against the tool's schema and turn them into a command line."""
    known = {a.name: a for a in tool.arguments}
    unknown = sorted(set(arguments) - set(known))
    if unknown:
        raise InvalidParams(f"{tool.name} does not take: {', '.join(unknown)}.")
    missing = [a.name for a in tool.arguments if a.required and a.name not in arguments]
    if missing:
        raise InvalidParams(f"{tool.name} needs: {', '.join(missing)}.")
    for group in tool.one_of:
        if sum(name in arguments for name in group) != 1:
            raise InvalidParams(f"{tool.name} needs exactly one of: {', '.join(group)}.")
    argv = list(tool.command)
    for argument in tool.arguments:
        if argument.name not in arguments:
            continue
        values = _values(argument, arguments[argument.name])
        if argument.kind == "boolean":
            if values == ["true"] and argument.option is not None:
                argv.append(argument.option)
            continue
        if argument.kind == "array" and argument.required and not values:
            raise InvalidParams(f"{argument.name} needs at least one item.")
        for value in values:
            # `--option=value`, so a value starting with "-" is never read as an option.
            argv.append(f"{argument.option}={value}" if argument.option else value)
    return argv


def _values(argument: ToolArgument, value: object) -> list[str]:
    """The argument's value(s) as command-line text, after a type check."""
    wrong = InvalidParams(f"{argument.name} must be a {argument.kind}.")
    if argument.kind == "array":
        if not isinstance(value, list):
            raise InvalidParams(f"{argument.name} must be an array.")
        items = [_item(argument, item) for item in cast(list[object], value)]
    elif argument.kind == "boolean":
        if not isinstance(value, bool):
            raise wrong
        return ["true" if value else "false"]
    elif argument.kind in ("number", "integer"):
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise wrong
        if argument.kind == "integer" and not isinstance(value, int):
            raise wrong
        items = [repr(value)]
    else:
        if not isinstance(value, str):
            raise wrong
        items = [value]
    if argument.choices and any(item not in argument.choices for item in items):
        raise InvalidParams(f"{argument.name} must be one of: {', '.join(argument.choices)}.")
    return items


def _item(argument: ToolArgument, item: object) -> str:
    if argument.items == "number":
        if isinstance(item, bool) or not isinstance(item, int | float):
            raise InvalidParams(f"{argument.name} must be an array of numbers.")
        return repr(item)
    if not isinstance(item, str):
        raise InvalidParams(f"{argument.name} must be an array of strings.")
    return item


def serve(
    tools: Iterable[Tool],
    runner: Runner,
    stdin: TextIO,
    stdout: TextIO,
    version: str,
) -> None:
    """Answer newline-delimited JSON-RPC messages until the input ends. No message, however
    malformed, stops the server: each gets an error reply and the next is still served."""
    by_name = {tool.name: tool for tool in tools}
    for line in stdin:
        if not line.strip():
            continue
        reply = _handle_line(line, by_name, runner, version)
        if reply is not None:
            # ASCII escapes keep every reply valid on any stream, even with lone surrogates.
            stdout.write(json.dumps(reply, ensure_ascii=True, allow_nan=False) + "\n")
            stdout.flush()


def _handle_line(
    line: str, tools: Mapping[str, Tool], runner: Runner, version: str
) -> dict[str, Any] | list[dict[str, Any]] | None:
    if "\ufffd" in line:  # stdin is decoded with errors="replace": the bytes weren't UTF-8
        return _error(None, PARSE_ERROR, "Parse error: the message is not UTF-8.")
    try:
        message: object = json.loads(line, parse_constant=_refuse_constant)
    except (ValueError, RecursionError):
        return _error(None, PARSE_ERROR, "Parse error: each line must be one JSON message.")
    if isinstance(message, list):  # a JSON-RPC batch (MCP 2025-03-26)
        batch = cast(list[object], message)
        if not batch:
            return _error(None, INVALID_REQUEST, "Invalid request: an empty batch.")
        replies = [_handle_safely(item, tools, runner, version) for item in batch]
        answered = [reply for reply in replies if reply is not None]
        return answered or None
    return _handle_safely(message, tools, runner, version)


def _refuse_constant(name: str) -> object:
    raise ValueError(f"{name} is not JSON.")


def _handle_safely(
    message: object, tools: Mapping[str, Tool], runner: Runner, version: str
) -> dict[str, Any] | None:
    try:
        return _handle(message, tools, runner, version)
    except Exception:  # noqa: BLE001 - one message must never stop the server
        request_id = _valid_id(message)
        return _error(request_id, INTERNAL_ERROR, "Internal error in the evalid MCP server.")


def _valid_id(message: object) -> str | int | None:
    if not isinstance(message, dict):
        return None
    request_id = cast(dict[str, object], message).get("id")
    if isinstance(request_id, str) or (
        isinstance(request_id, int) and not isinstance(request_id, bool)
    ):
        return request_id
    return None


def _handle(
    message: object, tools: Mapping[str, Tool], runner: Runner, version: str
) -> dict[str, Any] | None:
    if not isinstance(message, dict):
        return _error(None, INVALID_REQUEST, "Invalid request: expected a JSON object.")
    request = cast(dict[str, object], message)
    method = request.get("method")
    if method is None and ("result" in request or "error" in request):
        return None  # A response from the client; this server sends no requests.
    request_id = _valid_id(request)
    if request.get("jsonrpc") != "2.0" or not isinstance(method, str):
        return _error(request_id, INVALID_REQUEST, "Invalid request.")
    if "id" not in request:
        return None  # A notification, such as notifications/initialized: no reply.
    if request_id is None:
        return _error(None, INVALID_REQUEST, "Invalid request: the id must be a string or integer.")
    params = request.get("params")
    params = cast(dict[str, object], params) if isinstance(params, dict) else {}
    if method == "initialize":
        return _result(request_id, _initialize(params, version))
    if method == "ping":
        return _result(request_id, {})
    if method == "tools/list":
        return _result(request_id, {"tools": [_describe(tool) for tool in tools.values()]})
    if method == "tools/call":
        try:
            return _result(request_id, _call(params, tools, runner, version))
        except InvalidParams as error:
            return _error(request_id, INVALID_PARAMS, str(error))
    return _error(request_id, METHOD_NOT_FOUND, f"Method not found: {method}.")


def _initialize(params: Mapping[str, object], version: str) -> dict[str, Any]:
    requested = params.get("protocolVersion")
    chosen = requested if requested in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
    return {
        "protocolVersion": chosen,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": {"name": "evalid", "version": version},
        "instructions": (
            "Evalid's statistics for LLM evals. Each tool returns an evalid.result.v2 "
            "envelope; read its verdict (improved, equivalent, not_worse, worse, inconclusive or "
            "null), warnings and readings before claiming a change helped. If the envelope has "
            "`report_not_written`, no report was written; don't cite its path. Start with "
            "`advise` when unsure which analysis fits."
        ),
    }


def _describe(tool: Tool) -> dict[str, Any]:
    return {"name": tool.name, "description": tool.description, "inputSchema": tool.input_schema()}


def _call(
    params: Mapping[str, object], tools: Mapping[str, Tool], runner: Runner, version: str
) -> dict[str, Any]:
    name = params.get("name")
    tool = tools.get(name) if isinstance(name, str) else None
    if tool is None:
        raise InvalidParams(f"Unknown tool: {name}.")
    raw = params.get("arguments", {})
    if not isinstance(raw, dict):
        raise InvalidParams("arguments must be an object.")
    argv = arguments_to_argv(tool, cast(dict[str, object], raw))
    code, printed = runner(argv)
    envelope: dict[str, Any]
    try:
        envelope = cast(dict[str, Any], json.loads(printed))
    except json.JSONDecodeError:
        # The command wrote no JSON: its JSON target failed, or it crashed writing it.
        kind = "internal_error" if code == 3 else "refused_input"
        message = "The command wrote no result; see the server's standard error."
        envelope = error_envelope(" ".join(tool.command), version, code, kind, message)
    return {
        "content": [{"type": "text", "text": json.dumps(envelope, ensure_ascii=False)}],
        "structuredContent": envelope,
        # A blocked gate (exit 1) is a result, not a failure of the tool.
        "isError": code not in (0, 1),
    }


def _result(request_id: object, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id: object, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}
