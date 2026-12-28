"""The local MCP server: JSON-RPC over stdio, one tool per command (DR-0045)."""

import io
import json
from pathlib import Path
from typing import Any

import pytest

from evalid import cli

ROOT = Path(__file__).resolve().parents[1]
GETTING_STARTED = ROOT / "examples" / "getting-started"


def _session(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    stdin = io.StringIO("".join(json.dumps(m) + "\n" for m in messages))
    stdout = io.StringIO()
    stderr = io.StringIO()
    cli.serve_mcp(stdin, stdout, stderr)
    lines = [line for line in stdout.getvalue().splitlines() if line]
    return [json.loads(line) for line in lines]


def _init(request_id: int = 1) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "t"},
        },
    }


def _call(request_id: int, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }


def test_initialize_names_the_server_and_tools_capability() -> None:
    [reply] = _session([_init()])
    assert reply["id"] == 1
    result = reply["result"]
    assert result["protocolVersion"] == "2025-06-18"
    assert result["serverInfo"]["name"] == "evalid"
    assert "tools" in result["capabilities"]


def test_tools_list_has_one_tool_per_command_except_run_label_and_mcp() -> None:
    replies = _session([_init(), {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}])
    tools = {tool["name"]: tool for tool in replies[1]["result"]["tools"]}
    assert {"compare", "means", "classification_compare", "plan_paired", "advise"} <= set(tools)
    assert not {"run", "label", "mcp"} & set(tools)
    compare = tools["compare"]["inputSchema"]
    assert compare["type"] == "object"
    assert set(compare["required"]) == {"baseline", "candidate"}
    assert compare["properties"]["margin"]["type"] == "number"
    assert compare["properties"]["gate"]["type"] == "boolean"
    assert "json" not in compare["properties"]


def test_calling_compare_returns_the_json_envelope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    arguments = {
        "baseline": str(GETTING_STARTED / "results-v1.json"),
        "candidate": str(GETTING_STARTED / "results-v2.json"),
        "output": "compare.md",
    }
    replies = _session([_init(), _call(2, "compare", arguments)])
    result = replies[1]["result"]
    assert result["isError"] is False
    envelope = result["structuredContent"]
    assert envelope["schema"] == "evalid.result.v1"
    assert envelope["verdict"] == "improved"
    assert json.loads(result["content"][0]["text"]) == envelope
    assert (tmp_path / "compare.md").exists()


def test_a_refused_input_is_a_tool_error_not_a_protocol_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    arguments = {"baseline": "missing.json", "candidate": "x", "output": "c.md"}
    replies = _session([_init(), _call(2, "compare", arguments)])
    result = replies[1]["result"]
    assert result["isError"] is True
    error = result["structuredContent"]["error"]
    assert error["kind"] == "refused_input"
    assert "missing.json" in error["message"]


def test_bad_tool_arguments_are_refused_before_running(tmp_path: Path) -> None:
    replies = _session(
        [
            _init(),
            _call(2, "no_such_tool", {}),
            _call(3, "compare", {"baseline": "a.json"}),
            _call(4, "compare", {"baseline": "a", "candidate": "b", "surprise": 1}),
            _call(5, "compare", {"baseline": "a", "candidate": "b", "margin": "big"}),
        ]
    )
    # MCP treats an unknown tool or invalid arguments as a protocol error (-32602).
    for reply in replies[1:]:
        assert reply["error"]["code"] == -32602
    assert "no_such_tool" in replies[1]["error"]["message"]
    assert "candidate" in replies[2]["error"]["message"]
    assert "surprise" in replies[3]["error"]["message"]
    assert "margin" in replies[4]["error"]["message"]


def test_unknown_methods_and_malformed_lines_get_json_rpc_errors() -> None:
    stdin = io.StringIO(
        json.dumps(_init()) + "\nnot json\n"
        + json.dumps({"jsonrpc": "2.0", "id": 9, "method": "resources/list"}) + "\n"
        + json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"
        + json.dumps({"jsonrpc": "2.0", "id": 10, "method": "ping"}) + "\n"
    )  # fmt: skip
    stdout = io.StringIO()
    cli.serve_mcp(stdin, stdout, io.StringIO())
    replies = [json.loads(line) for line in stdout.getvalue().splitlines() if line]
    assert [r.get("id") for r in replies] == [1, None, 9, 10]
    assert replies[1]["error"]["code"] == -32700
    assert replies[2]["error"]["code"] == -32601
    assert replies[3]["result"] == {}


def test_tool_output_never_reaches_the_protocol_stream(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    arguments = {
        "baseline": str(GETTING_STARTED / "results-v1.json"),
        "candidate": str(GETTING_STARTED / "results-v2.json"),
        "output": "compare.md",
    }
    stdin = io.StringIO(json.dumps(_init()) + "\n" + json.dumps(_call(2, "compare", arguments)))
    stdout = io.StringIO()
    cli.serve_mcp(stdin, stdout, io.StringIO())
    replies = [json.loads(line) for line in stdout.getvalue().splitlines()]
    assert all(reply["jsonrpc"] == "2.0" for reply in replies)
    assert replies[1]["result"]["isError"] is False
    assert (tmp_path / "compare.md").exists()
    out, _ = capsys.readouterr()
    assert out == ""


def test_the_mcp_command_speaks_utf8_lines_over_real_stdio(tmp_path: Path) -> None:
    import subprocess
    import sys

    arguments = {"question": "compare", "outcome": "pass-fail"}
    messages = [_init(), _call(2, "advise", arguments)]
    completed = subprocess.run(
        [sys.executable, "-m", "evalid.cli", "mcp"],
        input="".join(json.dumps(m) + "\n" for m in messages).encode("utf-8"),
        capture_output=True,
        cwd=tmp_path,
        timeout=60,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr.decode("utf-8", "replace")
    assert b"\r\n" not in completed.stdout
    replies = [json.loads(line) for line in completed.stdout.decode("utf-8").splitlines()]
    assert [reply["id"] for reply in replies] == [1, 2]
    assert replies[1]["result"]["structuredContent"]["command"] == "advise"


def _ping(request_id: int) -> str:
    return json.dumps({"jsonrpc": "2.0", "id": request_id, "method": "ping"}) + "\n"


@pytest.mark.parametrize(
    "bad_line",
    [
        '{"jsonrpc": "2.0", "id": NaN, "method": "ping"}\n',
        '{"jsonrpc": "2.0", "id": "\\ud800", "method": "ping"}\n',
        '{"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "\\ud800"}}\n',
        "[" * 50000 + "\n",
        '{"jsonrpc": "2.0", "id": 3, "method": "ping"' + "\n",
    ],
)
def test_one_bad_message_never_stops_the_server(bad_line: str) -> None:
    stdout = io.StringIO()
    cli.serve_mcp(io.StringIO(bad_line + _ping(7)), stdout, io.StringIO())
    replies = [json.loads(line) for line in stdout.getvalue().splitlines() if line]
    assert replies[-1] == {"jsonrpc": "2.0", "id": 7, "result": {}}
    assert all(line.isascii() for line in stdout.getvalue().splitlines())


def test_invalid_utf8_on_real_stdin_gets_an_error_then_service(tmp_path: Path) -> None:
    import subprocess
    import sys

    completed = subprocess.run(
        [sys.executable, "-m", "evalid.cli", "mcp"],
        input=b"\xff\xfe not utf-8\n" + _ping(7).encode("utf-8"),
        capture_output=True,
        cwd=tmp_path,
        timeout=60,
        check=False,
    )
    replies = [json.loads(line) for line in completed.stdout.decode("utf-8").splitlines()]
    assert replies[0]["error"]["code"] == -32700
    assert replies[-1]["id"] == 7


def test_an_unexpected_error_in_a_tool_is_an_internal_error_reply(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def explode(argv: object) -> int:
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "main", explode)
    replies = _session([_init(), _call(2, "advise", {"question": "compare"})])
    assert replies[1]["error"]["code"] == -32603
    assert "boom" not in json.dumps(replies[1])


def test_ids_must_be_strings_or_integers_and_responses_are_ignored() -> None:
    lines: list[dict[str, Any]] = [
        {"jsonrpc": "2.0", "id": None, "method": "ping"},
        {"jsonrpc": "2.0", "id": 1.5, "method": "ping"},
        {"jsonrpc": "2.0", "id": True, "method": "ping"},
        {"jsonrpc": "2.0", "id": 5, "result": {}},
        {"jsonrpc": "2.0", "id": 0, "method": "ping"},
        {"jsonrpc": "2.0", "id": "a", "method": "ping"},
    ]
    replies = _session(lines)
    assert [r.get("error", {}).get("code") for r in replies] == [-32600, -32600, -32600, None, None]
    assert [r["id"] for r in replies[3:]] == [0, "a"]


def test_a_batch_gets_an_array_of_replies() -> None:
    batch = [
        {"jsonrpc": "2.0", "id": 1, "method": "ping"},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "nope"},
    ]
    stdout = io.StringIO()
    stdin = io.StringIO(json.dumps(batch) + "\n" + json.dumps([batch[1]]) + "\n[]\n")
    cli.serve_mcp(stdin, stdout, io.StringIO())
    replies = [json.loads(line) for line in stdout.getvalue().splitlines() if line]
    assert len(replies) == 2
    assert [r["id"] for r in replies[0]] == [1, 2]
    assert replies[0][1]["error"]["code"] == -32601
    assert replies[1]["error"]["code"] == -32600


def test_tool_descriptions_are_help_text_not_usage() -> None:
    replies = _session([_init(), {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}])
    for tool in replies[1]["result"]["tools"]:
        assert tool["description"], tool["name"]
        assert not tool["description"].startswith("usage:"), tool["name"]


def test_values_starting_with_a_dash_are_taken_literally(tmp_path: Path) -> None:
    arguments = {
        "baseline": str(GETTING_STARTED / "results-v1.json"),
        "candidate": str(GETTING_STARTED / "results-v2.json"),
        "output": "-report.md",
    }
    import os

    here = Path.cwd()
    os.chdir(tmp_path)
    try:
        replies = _session([_init(), _call(2, "compare", arguments)])
    finally:
        os.chdir(here)
    assert replies[1]["result"]["isError"] is False
    assert (tmp_path / "-report.md").exists()


def test_schema_types_and_refusals_for_flags_arrays_and_choices() -> None:
    from evalid.adapters.mcp_server import InvalidParams, arguments_to_argv

    tools = {tool.name: tool for tool in cli.mcp_tools()}
    compare = tools["compare"]
    assert "--gate" not in arguments_to_argv(
        compare, {"baseline": "a", "candidate": "b", "gate": False}
    )
    assert "--gate" in arguments_to_argv(compare, {"baseline": "a", "candidate": "b", "gate": True})
    schema = tools["repeated_measures"].input_schema()
    assert schema["properties"]["factor"]["minItems"] == 1
    with pytest.raises(InvalidParams):
        arguments_to_argv(
            tools["repeated_measures"], {"factor": [], "outcome": "number", "data": "d.csv"}
        )
    with pytest.raises(InvalidParams, match="one of"):
        arguments_to_argv(tools["repeated_measures"], {"factor": ["p"], "outcome": "number"})
    advise = tools["advise"].input_schema()["properties"]
    assert "enum" in advise["question"]
    with pytest.raises(InvalidParams):
        arguments_to_argv(tools["advise"], {"question": "not-a-question"})
    plan = tools["plan_detectable"]
    with pytest.raises(InvalidParams):
        arguments_to_argv(
            plan, {name: 1.5 for name in plan.input_schema()["required"]} | {"cases": 1.5}
        )


def test_a_blocked_gate_is_a_result_and_an_internal_error_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from evalid.adapters.mcp_server import Tool, serve

    tool = Tool("t", ("t",), "test", ())
    for code, printed, is_error, kind in [
        (1, '{"schema": "evalid.result.v1", "verdict": "worse"}', False, None),
        (3, "", True, "internal_error"),
        (2, "", True, "refused_input"),
    ]:
        stdout = io.StringIO()
        message = json.dumps(_call(2, "t", {})) + "\n"
        serve([tool], lambda argv, c=code, p=printed: (c, p), io.StringIO(message), stdout, "0")
        result = json.loads(stdout.getvalue())["result"]
        assert result["isError"] is is_error, code
        if kind:
            assert result["structuredContent"]["error"]["kind"] == kind
            assert result["structuredContent"]["evalid_version"] == "0"


def _minimal(argument: Any) -> object:
    if argument.choices:
        return [argument.choices[0]] if argument.kind == "array" else argument.choices[0]
    return {"string": "missing.csv", "number": 0.5, "integer": 10, "boolean": True}.get(
        argument.kind, ["missing.csv"] if argument.items == "string" else [0.5]
    )


def test_every_tool_answers_with_an_envelope_never_the_fallback(tmp_path: Path) -> None:
    import os

    here = Path.cwd()
    os.chdir(tmp_path)
    try:
        for request_id, tool in enumerate(cli.mcp_tools(), start=2):
            arguments = {a.name: _minimal(a) for a in tool.arguments if a.required}
            for group in tool.one_of:
                [first] = [a for a in tool.arguments if a.name == group[0]]
                arguments[first.name] = _minimal(first)
            [_, reply] = _session([_init(), _call(request_id, tool.name, arguments)])
            assert "result" in reply, (tool.name, reply)
            envelope = reply["result"]["structuredContent"]
            assert envelope["schema"] == "evalid.result.v1", tool.name
            assert envelope["command"] == " ".join(tool.command), tool.name
            message = envelope.get("error", {}).get("message", "")
            assert "wrote no result" not in message, (tool.name, message)
            assert envelope.get("error", {}).get("kind") != "internal_error", tool.name
    finally:
        os.chdir(here)


class TestWritePolicy:
    """In MCP mode a report stays inside the server's folder and never replaces a file the
    server did not write (DR-0045 amendment)."""

    @pytest.fixture(autouse=True)
    def _in_tmp(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.chdir(tmp_path)

    @staticmethod
    def compare(output: str | None, request_id: int = 2) -> dict[str, Any]:
        arguments = {
            "baseline": str(GETTING_STARTED / "results-v1.json"),
            "candidate": str(GETTING_STARTED / "results-v2.json"),
        }
        if output is not None:
            arguments["output"] = output
        [_, reply] = _session([_init(), _call(request_id, "compare", arguments)])
        return reply["result"]

    def _assert_refused(self, result: dict[str, Any], words: str) -> None:
        assert result["isError"] is True
        error = result["structuredContent"]["error"]
        assert error["kind"] == "refused_input"
        assert words in error["message"]

    def test_a_new_report_inside_the_folder_is_written(self, tmp_path: Path) -> None:
        result = self.compare("reports/c.md")
        assert result["isError"] is False
        assert (tmp_path / "reports" / "c.md").exists()

    def test_paths_outside_the_folder_are_refused(self, tmp_path: Path) -> None:
        outside = tmp_path.parent / f"{tmp_path.name}-outside.md"
        for target in (str(outside), f"../{outside.name}"):
            self._assert_refused(self.compare(target), "inside the folder")
            assert not outside.exists()

    def test_a_file_the_server_did_not_write_is_never_replaced(self, tmp_path: Path) -> None:
        notes = tmp_path / "notes.md"
        notes.write_text("mine", encoding="utf-8")
        self._assert_refused(self.compare("notes.md"), "did not write")
        assert notes.read_text(encoding="utf-8") == "mine"

    def test_its_own_report_may_be_replaced_until_someone_edits_it(self, tmp_path: Path) -> None:
        assert self.compare(None)["isError"] is False
        assert self.compare(None, 3)["isError"] is False  # the default path, again
        report = tmp_path / "evals" / "runs" / "comparison.md"
        report.write_text("edited by hand", encoding="utf-8")
        self._assert_refused(self.compare(None, 4), "changed since")
        assert report.read_text(encoding="utf-8") == "edited by hand"

    def test_the_servers_own_state_folder_is_off_limits(self) -> None:
        self._assert_refused(self.compare(".evalid/mcp-reports.json"), ".evalid")

    def test_a_hard_link_is_refused(self, tmp_path: Path) -> None:
        import os

        outside = tmp_path.parent / f"{tmp_path.name}-victim.md"
        outside.write_text("keep", encoding="utf-8")
        try:
            os.link(outside, tmp_path / "link.md")
        except OSError:
            pytest.skip("Hard links are not available here.")
        self._assert_refused(self.compare("link.md"), "did not write")
        assert outside.read_text(encoding="utf-8") == "keep"

    def test_a_symlinked_folder_leading_outside_is_refused(self, tmp_path: Path) -> None:
        outside = tmp_path.parent / f"{tmp_path.name}-dir"
        outside.mkdir()
        try:
            (tmp_path / "out").symlink_to(outside, target_is_directory=True)
        except OSError:
            pytest.skip("Creating symlinks needs extra rights on this system.")
        self._assert_refused(self.compare("out/c.md"), "inside the folder")
        assert not (outside / "c.md").exists()

    def test_gate_is_not_a_tool(self) -> None:
        assert "gate" not in {tool.name for tool in cli.mcp_tools()}

    def test_the_cli_itself_is_unchanged(self, tmp_path: Path) -> None:
        outside = tmp_path.parent / f"{tmp_path.name}-cli.md"
        argv = ["compare", "--baseline", str(GETTING_STARTED / "results-v1.json")]
        argv += ["--candidate", str(GETTING_STARTED / "results-v2.json"), "--output", str(outside)]
        assert cli.main(argv) == 0
        assert outside.exists()


class TestWritePolicyEvasions:
    """Ways around the write policy found in review (DR-0045 amendment)."""

    @pytest.fixture(autouse=True)
    def _in_tmp(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.chdir(tmp_path)

    compare = staticmethod(TestWritePolicy.compare)

    def _refused(self, output: str) -> str:
        result = self.compare(output)
        assert result["isError"] is True, output
        error = result["structuredContent"]["error"]
        assert error["kind"] == "refused_input", output
        return str(error["message"])

    @pytest.mark.parametrize(
        "output",
        [".EVALID/mcp-reports.json", ".evalid./x.md", ".Evalid", ".evalid ", "evalid~1/x.md"],
    )
    def test_the_state_folder_in_any_spelling_is_refused(self, output: str) -> None:
        message = self._refused(output)
        assert ".evalid" in message or "name" in message

    def test_a_state_folder_attack_never_breaks_later_reports(self) -> None:
        self.compare(".EVALID")
        assert self.compare("a.md")["isError"] is False
        assert self.compare("a.md", 3)["isError"] is False

    @pytest.mark.parametrize("output", ["notes.md:evil", "notes.md::$DATA", "sub:x/a.md"])
    def test_stream_and_colon_names_are_refused(self, tmp_path: Path, output: str) -> None:
        notes = tmp_path / "notes.md"
        notes.write_text("mine", encoding="utf-8")
        before = notes.stat().st_mtime_ns
        self._refused(output)
        assert notes.read_text(encoding="utf-8") == "mine"
        assert notes.stat().st_mtime_ns == before

    @pytest.mark.parametrize(
        "output", ["CON", "com1", "PRN.md", "lpt1.txt", "AUX", "nul", "CONOUT$", "out/Com9.md"]
    )
    def test_device_names_are_refused_on_every_system(self, output: str) -> None:
        assert "reserved" in self._refused(output)

    @pytest.mark.parametrize("output", ["report.md.", "report.md ", "dir./a.md"])
    def test_names_windows_would_silently_change_are_refused(self, output: str) -> None:
        assert "end with" in self._refused(output)

    def test_an_unreadable_record_means_nothing_may_be_replaced(self, tmp_path: Path) -> None:
        assert self.compare("a.md")["isError"] is False
        (tmp_path / ".evalid" / "mcp-reports.json").write_text("{not json", encoding="utf-8")
        assert "did not write" in self._refused("a.md")

    def test_a_failed_command_records_nothing(self, tmp_path: Path) -> None:
        arguments = {"baseline": "missing.json", "candidate": "x.json", "output": "f.md"}
        [_, reply] = _session([_init(), _call(2, "compare", arguments)])
        assert reply["result"]["isError"] is True
        assert not (tmp_path / "f.md").exists()
        record = tmp_path / ".evalid" / "mcp-reports.json"
        assert not record.exists() or "f.md" not in record.read_text(encoding="utf-8")

    def test_a_junction_leading_outside_is_refused(self, tmp_path: Path) -> None:
        import sys

        if sys.platform != "win32":
            pytest.skip("Junctions are a Windows feature; symlinks are tested elsewhere.")
        import _winapi  # pyright: ignore[reportMissingModuleSource]

        outside = tmp_path.parent / f"{tmp_path.name}-junction-target"
        outside.mkdir()
        _winapi.CreateJunction(str(outside), str(tmp_path / "j"))  # pyright: ignore
        assert "inside the folder" in self._refused("j/c.md")
        assert not (outside / "c.md").exists()


class TestWritePolicyPlacement:
    """The command writes to a staging file; the server places it with an exclusive create,
    so a file that appears at the target while the command runs is never replaced, and the
    record holds the hash of the bytes placed (DR-0045 amendment, 2026-12-22)."""

    @pytest.fixture(autouse=True)
    def _in_tmp(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.chdir(tmp_path)

    compare = staticmethod(TestWritePolicy.compare)

    def test_a_file_that_appears_while_the_command_runs_is_kept(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        real_main = cli.main

        def racing_main(argv: list[str]) -> int:
            (tmp_path / "race.md").write_text("theirs", encoding="utf-8")
            return real_main(argv)

        monkeypatch.setattr(cli, "main", racing_main)
        result = self.compare("race.md")
        assert result["isError"] is False
        assert "appeared" in result["structuredContent"]["report_not_written"]
        assert result["structuredContent"]["result"] is not None
        assert (tmp_path / "race.md").read_text(encoding="utf-8") == "theirs"
        assert sorted(p.name for p in tmp_path.iterdir()) == [".evalid", "race.md"]

    def test_the_record_holds_the_hash_of_the_bytes_placed(self, tmp_path: Path) -> None:
        import hashlib

        assert self.compare("c.md")["isError"] is False
        ledger = json.loads((tmp_path / ".evalid" / "mcp-reports.json").read_text("utf-8"))
        placed = (tmp_path / "c.md").read_bytes()
        assert ledger["reports"] == {"c.md": hashlib.sha256(placed).hexdigest()}

    def test_no_staging_file_is_left_behind(self, tmp_path: Path) -> None:
        assert self.compare("reports/c.md")["isError"] is False
        result = self.compare("reports/c.md", 3)
        assert result["isError"] is False
        assert "evalid-staging" not in json.dumps(result)
        assert [p.name for p in (tmp_path / "reports").iterdir()] == ["c.md"]

    def test_a_failed_command_leaves_no_staging_file(self, tmp_path: Path) -> None:
        [_, reply] = _session(
            [
                _init(),
                _call(
                    2,
                    "compare",
                    {
                        "baseline": "missing.json",
                        "candidate": "missing.json",
                        "output": "reports/c.md",
                    },
                ),
            ]  # fmt: skip
        )
        assert reply["result"]["isError"] is True
        folder = tmp_path / "reports"
        assert not folder.exists() or not any(folder.iterdir())

    def test_a_symlink_that_appears_at_the_target_is_not_followed(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        outside = tmp_path.parent / f"{tmp_path.name}-victim.md"
        outside.write_text("keep", encoding="utf-8")
        real_main = cli.main

        def racing_main(argv: list[str]) -> int:
            (tmp_path / "link.md").symlink_to(outside)
            return real_main(argv)

        try:
            (tmp_path / "probe").symlink_to(outside)
        except OSError:
            pytest.skip("Creating symlinks needs extra rights on this system.")
        (tmp_path / "probe").unlink()
        monkeypatch.setattr(cli, "main", racing_main)
        assert "report_not_written" in self.compare("link.md")["structuredContent"]
        assert outside.read_text(encoding="utf-8") == "keep"


class TestWritePolicyPlacementReview:
    """Findings of the review of report placement (DR-0045 amendment, 2026-12-22)."""

    @pytest.fixture(autouse=True)
    def _in_tmp(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.chdir(tmp_path)

    compare = staticmethod(TestWritePolicy.compare)

    def test_a_failing_command_names_neither_the_staging_file_nor_the_folder(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "x").write_text("a file, not a folder", encoding="utf-8")
        result = self.compare("x/c.md")
        assert result["isError"] is True
        text = json.dumps(result)
        assert "evalid-staging" not in text
        assert tmp_path.name not in text

    def test_a_replacement_that_fails_leaves_nothing_behind(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import os

        assert self.compare("c.md")["isError"] is False
        before = (tmp_path / "c.md").read_bytes()

        def locked(*_: object) -> None:
            raise PermissionError("in use")

        monkeypatch.setattr(os, "replace", locked)
        result = self.compare("c.md", 3)
        assert result["isError"] is False
        assert "could not be replaced" in result["structuredContent"]["report_not_written"]
        assert sorted(p.name for p in tmp_path.iterdir()) == [".evalid", "c.md"]
        assert (tmp_path / "c.md").read_bytes() == before

    def test_a_report_edited_while_the_command_runs_is_kept(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert self.compare("c.md")["isError"] is False
        real_main = cli.main

        def racing_main(argv: list[str]) -> int:
            (tmp_path / "c.md").write_text("edited", encoding="utf-8")
            return real_main(argv)

        monkeypatch.setattr(cli, "main", racing_main)
        result = self.compare("c.md", 3)
        assert result["isError"] is False
        assert "changed" in result["structuredContent"]["report_not_written"]
        assert (tmp_path / "c.md").read_text(encoding="utf-8") == "edited"
        assert sorted(p.name for p in tmp_path.iterdir()) == [".evalid", "c.md"]


def test_an_agent_gets_a_holdout_verdict_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Through MCP an agent can ask for a holdout verdict, which is logged and limited (DR-0052)."""
    monkeypatch.chdir(tmp_path)
    runs = GETTING_STARTED / "results-v1.json", GETTING_STARTED / "results-v2.json"
    split = ["holdout", "split", "--run", str(runs[0]), "--fraction", "0.5"]
    assert cli.main([*split, "--manifest", "holdout.json"]) == 0
    arguments = {"manifest": "holdout.json", "baseline": str(runs[0]),
                 "candidate": [str(runs[1])], "output": "verdict.md"}  # fmt: skip
    [_, reply] = _session([_init(), _call(2, "holdout_verdict", arguments)])
    assert reply["result"]["isError"] is False
    assert reply["result"]["structuredContent"]["result"]["phase"] == "verdict"
    assert (tmp_path / "verdict.md").exists()
    log = json.loads((tmp_path / "holdout.json").read_text(encoding="utf-8"))["log"]
    assert [entry["kind"] for entry in log] == ["verdict"]
    [_, again] = _session([_init(), _call(3, "holdout_verdict", arguments)])
    assert again["result"]["isError"] is True


def test_a_holdout_verdict_survives_a_report_that_cannot_be_placed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A verdict is spent when it is logged, so a report the server cannot place must not
    take the verdict with it: the agent still gets the result, and is told the report was
    not written (DR-0045 and DR-0052 amendments)."""
    monkeypatch.chdir(tmp_path)
    runs = GETTING_STARTED / "results-v1.json", GETTING_STARTED / "results-v2.json"
    split = ["holdout", "split", "--run", str(runs[0]), "--fraction", "0.5"]
    assert cli.main([*split, "--manifest", "holdout.json"]) == 0
    real_main = cli.main

    def racing_main(argv: list[str]) -> int:
        (tmp_path / "verdict.md").write_text("theirs", encoding="utf-8")
        return real_main(argv)

    monkeypatch.setattr(cli, "main", racing_main)
    arguments = {"manifest": "holdout.json", "baseline": str(runs[0]),
                 "candidate": [str(runs[1])], "output": "verdict.md"}  # fmt: skip
    [_, reply] = _session([_init(), _call(2, "holdout_verdict", arguments)])
    content = reply["result"]["structuredContent"]
    assert reply["result"]["isError"] is False
    assert content["result"]["phase"] == "verdict"
    assert content["verdict"] is not None
    assert "appeared" in content["report_not_written"]
    assert "verdict.md" in content["report_not_written"]
    assert (tmp_path / "verdict.md").read_text(encoding="utf-8") == "theirs"
    log = json.loads((tmp_path / "holdout.json").read_text(encoding="utf-8"))["log"]
    assert [entry["kind"] for entry in log] == ["verdict"]
    assert "evalid-staging" not in json.dumps(reply)
    assert str(tmp_path) not in json.dumps(reply)


def test_the_server_tells_agents_what_report_not_written_means() -> None:
    [reply] = _session([_init()])
    assert "report_not_written" in reply["result"]["instructions"]


def test_a_placement_failure_without_a_json_result_is_still_a_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If the command printed no JSON envelope, the server can't add the reason to it, so
    it refuses with the reason instead of failing internally."""
    monkeypatch.chdir(tmp_path)

    def silent_main(argv: list[str]) -> int:
        staged = Path(argv[len(argv) - 1 - argv[::-1].index("--output") + 1])
        staged.write_text("report", encoding="utf-8")
        (tmp_path / "c.md").write_text("theirs", encoding="utf-8")
        print("not json")
        return 0

    monkeypatch.setattr(cli, "main", silent_main)
    result = TestWritePolicy.compare("c.md")
    assert result["isError"] is True
    assert "appeared" in result["structuredContent"]["error"]["message"]
    assert (tmp_path / "c.md").read_text(encoding="utf-8") == "theirs"
