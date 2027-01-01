# DR 0045: A local MCP server built on the standard library

- **Status:** accepted
- **Date:** 2026-12-22
- **Applies to:** `evalid mcp`; how agents call Evalid

## Decision

`evalid mcp` runs a Model Context Protocol server over stdio: newline-delimited JSON-RPC 2.0, UTF-8, `\n` line endings on every platform. It implements `initialize`, `ping`, `tools/list` and `tools/call`, and ignores notifications. It supports protocol versions 2025-06-18, 2025-03-26 and 2024-11-05, answering with the client's version when it is one of these.

- **One tool per command,** named by its words with underscores (`compare`, `classification_compare`, `plan_paired`). `run`, `label` and `mcp` are not tools.
- **Input schemas are read from the command's own options,** so a new option appears in the tool without extra code: numbers, integers, flags (booleans), repeated options (arrays, at least one item when required), choices (enums), required options and required either-or groups (`oneOf`). What the schema expresses is checked before anything runs; a failure is a JSON-RPC error (-32602). Rules that live in the command's own code rather than its options (for example, `means` needs `--baseline` and `--candidate` or `--data`) are checked by the command and come back as an `isError` result.
- **Values are passed as `--option=value`,** so a value that starts with `-` is never read as an option.
- **Tool descriptions are the commands' help text,** the same line `evalid --help` shows.
- **A call runs the command in-process with `--json -`** and returns its `evalid.result.v1` envelope (DR-0044) as `structuredContent` and as text. `isError` is true for a refused input or an internal error; a blocked gate (exit 1) is a result, not an error.
- **The output stream carries only protocol messages,** ASCII-escaped JSON, one per line. The command's usual lines go to the server's standard error.
- **No message stops the server.** Invalid JSON, `NaN`, bytes that are not UTF-8 and over-deep nesting get -32700; a wrong `id` type (MCP allows a string or an integer) gets -32600; an unexpected error gets -32603 without its details. Responses from the client are ignored. A batch (MCP 2025-03-26) gets an array of replies.
- **When a command wrote no JSON** (its JSON target failed, or it crashed), the server builds the error envelope itself: `internal_error` for exit 3, otherwise `refused_input`.

The server has the CLI's trust model (DR-0038): one local user, files on that user's machine, the same path guards. It opens no network port.

## Reason

Agents can then ask Evalid for a verdict before claiming a change helped, and read typed results instead of Markdown. MCP over stdio is a small protocol; writing it on the standard library keeps the runtime dependency-free (DR-0006).

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Standard-library server** | No dependency; small, fully tested | Protocol changes must be followed by hand |
| The official `mcp` Python SDK | Tracks the protocol; more features (resources, prompts, HTTP) | A runtime dependency tree against DR-0006; needs the maintainer's OK |
| Agents shell out to `evalid --json -` | Nothing to build | No tool discovery or schemas; each agent needs its own instructions |

## Consequences

- Resources, prompts, sampling and the HTTP transport are not implemented; they are added only when a use needs them.
- Tool descriptions come from the commands' help text, so help text is now part of the agent-facing interface.

## Revisit when

An MCP client needs a protocol version or feature this server lacks, or remote (HTTP) access is wanted; then reconsider the SDK.

## Amendment (2026-12-22): where an MCP caller may write

A review found that an agent could name any `output` path the user can write and so replace an unrelated file. DR-0038's guards assume a person typing the command; an agent may act on text injected into a file it read. The maintainer chose to confine reports. In MCP mode only (the CLI is unchanged):

- **A report stays inside the folder the server runs in,** after symbolic links are resolved; `../` and absolute paths elsewhere are refused.
- **Nothing is written inside `.evalid/`,** where the server keeps its record.
- **An existing file is replaced only if the server wrote it and it is unchanged since.** The record, `.evalid/mcp-reports.json`, holds each report's path and SHA-256 hash. A file the server did not write, a file someone edited and a hard-linked file are refused; the caller chooses a new path. A missing or unreadable record means nothing may be replaced.
- **A default report path is checked like any other,** so a report an earlier CLI run left there must be moved or a new path given.
- **Names Windows reads differently are refused on every system:** a `:` (alternate data streams such as `notes.md:x`), device names (`CON`, `COM1`, `PRN.md` and the rest, in any case and with any extension), 8.3 aliases (`EVALID~1`) and names ending in a dot or space. The state folder is matched however it is spelled (`.EVALID`, `.evalid.`), and the server creates `.evalid/` when it starts so that its real name is what paths resolve to.
- **A record that can't be saved never fails a call:** the report stands, and it can't be replaced later. A refused or failed command records nothing.
- **`gate` is not a tool:** it writes the paths its config names and the CI's output files. `compare` with a margin gives an agent the same verdict.

A refusal is an `isError` result with `refused_input`, written before the command runs.

**Known gap, accepted:** the check runs before the command writes, so another local process could create the target or swap a parent folder for a link in between, and the server would then record that file as its own. The server answers one call at a time and an MCP caller can't do this on its own; it needs a second local process, which DR-0038's one-user trust model already covers. Ticketed: write new reports with an exclusive create and record the hash of the bytes written.

**Options weighed:** accept and document (rejected: an injected instruction could overwrite any user file); drop `output` from the tools (rejected: the Markdown report is useful to the person reading along); confine (chosen). **Cost accepted:** an agent must pick a new name when a file is in the way, and the record is one more file in `.evalid/`.

## Amendment (2026-12-22): placing the report

The ticketed gap is narrowed. In MCP mode the command now writes its report to a staging file with an unguessable name beside the target, and the server places it:

- **A new report is created exclusively** (`O_CREAT | O_EXCL`, with `O_NOFOLLOW` where the system has it). A file or link that appeared at the target while the command ran is never replaced or followed; the call is refused and the caller picks a new path.
- **A replacement is checked again just before it is made,** against the recorded hash, and then swapped in with an atomic rename, which replaces a link rather than following it.
- **The record holds the hash of the bytes the server placed,** not of whatever is at the path afterward.
- **The staging file is always removed,** including when the command fails or the placement does, and the reply never names it or the server's folder. A placement that fails (a report open in another program on Windows) is a refusal, not an internal error.

**Remaining gap, accepted:** a second local process could still swap a parent folder for a link between the server's last check and its write. Closing that needs directory handles (`openat`), which Windows does not offer through Python; DR-0038's one-user trust model covers it.

## Amendment (2026-12-22): a report that can't be placed keeps the result

A placement that fails is no longer a refusal. The command has already run, and a holdout verdict is spent once it is logged, so refusing would throw away a result the caller can't get again. The server now returns the command's own result and exit code, with a `report_not_written` field giving the reason (the target appeared, changed, or could not be replaced or written). The field is an addition to the `evalid.result.v1` envelope, which DR-0044 allows. Nothing else changes: a file that appeared or changed at the target is still never replaced, and no staging file is left behind.

**Rejected:** keeping the refusal for every command but holdout verdicts (two rules for one failure); leaving the report under its staging name (the reply would have to name it, which the earlier amendment rules out).

## Amendment, 2026-12-31: what `compare` covers

`compare` with a margin applies the gate's rules to new errors, edited cases and stopped runs ([DR-0062](DR-0062-compare-follows-the-gate.md)). It doesn't check critical cases, critical checks or limits, and only warns about missing repeats, so its verdict can differ from the gate's.
