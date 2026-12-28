# Evidence: trust boundaries for a local release (2026-12-15)

**Claim:** text and paths from input files are data. They can't choose where the platform writes, add structure to a report, overwrite an input, or receive the caller's secrets ([DR-0038](../../docs/decisions/DR-0038-local-trust-boundaries.md); findings M1, M2, M7, S4, S5 and S9 of the [local release audit](../../docs/quality/2026-12-15-local-release-audit.md)).

**State:** verified locally on Windows. The two symlink tests skip here (no symlink rights) and run on the Linux leg of CI once it is enabled.

## Checks

[checks.txt](checks.txt): the full suite, ruff and pyright strict. `tests/test_hardening.py` holds 39 tests for this slice, each written to fail first.

## Reproductions, run again

[run.txt](run.txt), using the inputs in [inputs/](inputs/). Each attack below was reproduced by the audit or the review before the fix:
- **A gate config writing outside its repository:** refused (exit 2). Before, it wrote a `.bat` file outside the consumer folder.
- **An executable output type:** `report = "out/run.bat"` is refused; outputs must be `.md` and `.json`.
- **A UNC path** (`//attacker.example/share/b.json`): refused before any file-system call, so Windows never contacts the host.
- **A hard link planted at the old staging name** (`out/.gate-report.md.partial`): the gate now stages under a fresh random name, and the linked file outside the outputs is unchanged. Before the fix, the review showed this overwriting a file outside the repository.
- **A multi-line `case_id`:** refused.
- **Hostile case IDs, tags and consumer name:** [hostile-compare.md](hostile-compare.md) and [gate-report.md](gate-report.md) show them as inert text. They contain no link, image, HTML or autolink. The console line still prints the name as typed, since a terminal doesn't render Markdown.
- **`--output` naming an input:** refused, and the input is unchanged.

## Not shown here, covered by tests

- **The child environment:** a canary `OPENAI_API_KEY` never reaches Promptfoo. Both real runners still pass the local suite (2/2) with the allowlist.
- **`--no-write`:** Promptfoo's databases are unchanged after `eval-platform run` and `npm run eval`.
- **Labelling:** formula-like case IDs and case types are refused; request bodies over 1 MiB, or of unknown length, get status 413.
