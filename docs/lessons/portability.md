# Portability lessons

Operating-system surprises met while building evalid. Each entry: symptom, cause, fix, and the guard that keeps it fixed. Read this before touching file, path, process or console code.

## Reports differed in bytes between Windows and Linux (2026-12-16)

- **Symptom:** the same input gave reports that differed only in line endings.
- **Cause:** `Path.write_text` translates `\n` to the platform's line ending, CRLF on Windows.
- **Fix:** every report is written by `adapters/markdown_text.write_report` with `newline="\n"` (DR-0040).
- **Guard:** `tests/test_performance.py` checks a report's bytes and that no report writer calls `write_text` directly.

## The console showed escapes on UTF-8 terminals (2026-12-16)

- **Symptom:** `ρ²` printed as `\u03c1\xb2` everywhere.
- **Cause:** output was escaped to ASCII to survive a cp1252 console, whatever the stream could show.
- **Fix:** `_say` escapes only the characters the stream's encoding can't encode; all command output goes through it (DR-0040).
- **Guard:** a test writes the same text to UTF-8, cp1252 and ASCII streams.

## A UNC path in a config contacted a network host (2026-12-15)

- **Symptom:** on Windows, `baseline = "//host/share/b.json"` in a gate config reached the host before being refused.
- **Cause:** `Path.resolve()` and `is_symlink()` touch the file system, and a UNC path names a server.
- **Fix:** anchored paths (a drive, a root or a share) are refused before any file-system call (DR-0038).
- **Guard:** `tests/test_hardening.py` checks that no path is resolved for those values.

## Application Control blocked compiled modules (2026-12-16)

- **Symptom:** `ImportError: DLL load failed ... An Application Control policy has blocked this file` for Hypothesis's `_native` module, and the console-script `.exe` in a fresh virtual environment.
- **Cause:** Smart App Control, enforcing on the development machine, blocks native files without a known signature or reputation; freshly built Python packages often have neither. The files had not changed.
- **Fix:** none in the code; the policy is the machine owner's. The wheel smoke test calls the CLI through Python. Day-to-day development moved to WSL 2 Ubuntu, where the full suite runs (1,567 tests, none skipped, 2026-12-16).
- **Guard:** run the full suite on Linux (WSL now, CI once enabled), where the policy does not apply.

## The smoke test pinned another tool's exit code (2026-12-16)

- **Symptom:** on Ubuntu the wheel smoke test failed at "a wheel build without the page is refused", although the build was refused with the right message.
- **Cause:** the check expected exit 2, but that code is uv's, not ours: uv 0.12 (Windows) returns 2 and uv 0.13 (Ubuntu) returns 1.
- **Fix:** the check accepts any failing exit code and still requires the refusal message.
- **Guard:** `scripts/smoke_wheel.py` pins exit codes only for evalid's own commands (DR-0039's 0/1/2/3/130).

## JSON on a Windows pipe broke on η² (2026-12-22)

- **Symptom:** `evalid anova ... --json - > out.json` left cut-off JSON and exited 3 with `UnicodeEncodeError`.
- **Cause:** a redirected Windows stdout uses the legacy code page (cp1252), which cannot hold η², − or ×; `json.dump` with `ensure_ascii=False` wrote part of the text before failing. pytest's `capsys` is UTF-8, so the tests passed.
- **Fix:** JSON to standard output is escaped to ASCII (still strict JSON) and written in one piece; files stay UTF-8. `evalid mcp` reconfigures its stdio to UTF-8 with `\n` line endings.
- **Guard:** `test_json_to_a_cp1252_pipe_is_whole_ascii_json` writes through a cp1252 `TextIOWrapper`; `test_the_mcp_command_speaks_utf8_lines_over_real_stdio` runs the server as a real process.

## Path checks that Windows names slipped past (2026-12-22)

- **Symptom:** a review got MCP reports past the write policy on Windows: `.EVALID/x` and `.evalid./x` wrote into the state folder, `notes.md:evil` added a stream to a user's file, and `CON` and `COM1` sent the report to a device.
- **Cause:** `Path.resolve()` keeps the given case and trailing dots for parts that don't exist yet, `notes.md:evil` resolves to a path that "doesn't exist", and device names resolve inside the folder while `exists()` is False.
- **Fix:** the policy refuses, on every OS, any name with `:`, a trailing dot or space, a device name in any case or extension, or an 8.3 alias; it matches the state folder case-insensitively and creates it at start so it resolves to its real name.
- **Guard:** `TestWritePolicyEvasions` in `tests/test_mcp_server.py`, including a junction test that runs on Windows without extra rights.
