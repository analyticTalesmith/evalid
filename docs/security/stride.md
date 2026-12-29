# STRIDE threat model

**Scope:** the local release (updated 2026-12-28):
- the `evalid` CLI and its analyses;
- the local Promptfoo runner;
- the consumer gate (`evalid gate` and the reusable `eval-gate.yml` workflow, [DR-0007](../decisions/DR-0007-gate-command-and-reusable-workflow.md));
- the local MCP server ([DR-0045](../decisions/DR-0045-local-mcp-server.md));
- the local labelling tool ([DR-0017](../decisions/DR-0017-local-labelling-tool.md));
- the separate Ollama demo with its tracing gateway.

The platform is single-user and runs on the user's machine. No hosted service is in scope.

## Trust boundaries

| Boundary | Trusted side | Untrusted input | Rule |
|---|---|---|---|
| Input files | The CLI and its reports | Promptfoo exports, Inspect AI logs, JSONL and CSV files, accepted baselines, drift series, holdout manifests, TOML configs and cases files, possibly from a cloned repository or a pull request | Text and paths from input files are data: they cannot choose where the platform writes, add structure to a report, or overwrite an input (DR-0038) |
| Gate config | The consumer's repository | `eval-gate.toml` in a pull request | Paths must stay inside the enclosing repository; outputs must be `.md` and `.json` and not symlinks |
| Reports | The reader of a published report | Labels, case IDs, tags, group and class names, file names | Every such string is escaped with `escape_cell` (no tables broken, no links, images, HTML or autolinks) |
| MCP server | The folder the server runs in | Tool arguments from an agent, which may act on text injected into a file it read | Reports stay inside that folder and outside `.evalid/`; a file is replaced only if the server wrote it and it is unchanged since; `gate` is not a tool; failures don't show the server's folder (DR-0045) |
| Child processes | The user's shell environment | Promptfoo and the `uv run python` provider it starts | An allowlisted environment: no API keys, `OTEL_*` or `PROMPTFOO_*` overrides from the caller; sharing, telemetry and result storage off |
| Labelling tool | One local user | Any local process or browser tab | Bound to 127.0.0.1; Host-header allowlist; a custom header on every write, with no CORS; bodies over 1 MiB refused. There is no login, and the adjudication view shows every rater's labels by design |
| Network | The local machine | Proxy settings, redirects | Ollama and trace endpoints accept only loopback HTTP without credentials, path, query or fragment, and connect to the address rebuilt from the checked parts; the Ollama client ignores proxy settings and refuses redirects (DR-0042); the trace exporter may still honour gRPC proxy settings (ticketed); spans carry metadata only; no telemetry content flags anywhere |

## Threats

| Threat | Example | Mitigation / evidence / state |
|---|---|---|
| Spoofing | Baseline and candidate exports are mislabelled or mismatched | Stable case IDs and exact case-set equality are required, and reference labels must match between runs. Implemented and tested |
| Spoofing | A browser tab on another site writes labels into the labelling tool | Host allowlist (DNS rebinding) and a custom header on writes (cross-site requests fail at preflight). Implemented and tested |
| Tampering | A gate config writes outside its repository, or names an executable file type | Paths confined to the repository; `.md` and `.json` suffixes only; symlinked outputs refused (DR-0038). Implemented and tested. Before DR-0038 this was reproduced: a `.bat` file was written outside the consumer folder |
| Tampering | `--output` overwrites an input or writes through a symlink | Refused before any work (DR-0038). Implemented and tested |
| Tampering | An injected instruction makes an agent overwrite a file through `evalid mcp` | Reports confined to the server's folder and created exclusively. Implemented and tested. Another local process swapping a parent folder at the last moment is a residual risk (DR-0045) |
| Tampering | A holdout manifest or its log is edited to allow more verdicts | The seal is a plain hash: it catches accidental or casual edits, not a determined one, and doesn't cover the log (DR-0052). Residual risk |
| Tampering | A result file is changed after an evaluation run | Source exports are kept locally; there is no signature or provenance check. Residual risk |
| Tampering | A new review key replaces the one existing labels depend on, so versions are swapped unnoticed | `review prepare` never overwrites its cases or key file, and `review runs` refuses ratings for items the key lacks. Implemented and tested. A hand-edited key is trusted |
| Tampering | A labelling cases file or a rater name holds a spreadsheet formula | Rater names, dimension, adjudicator, case IDs and case types may not start with `=`, `+`, `-` or `@`; notes keep a leading apostrophe. Implemented and tested |
| Repudiation | A reviewer can't reproduce how a report was calculated | Reports give confidence, method, seed, iterations and counts. The code revision is not included yet |
| Information disclosure | Private prompts or outputs enter a report or a tracked file | Readers keep only IDs, labels and numbers; reports never include prompts, outputs or notes; full exports default to the ignored `evals/runs/`; `reports/` is ignored; Promptfoo runs with `--no-write`, so its database holds no results. Tests plant private canary text and check every report |
| Information disclosure | Secrets in the caller's shell reach Promptfoo or its logs | An allowlisted child environment in both runners (DR-0038). A canary API key is tested |
| Information disclosure | A published report leaks local paths | Reports print no absolute paths. Evidence folders are checked for local paths before committing |
| Information disclosure | A crafted label in a published report tracks readers or links to a phishing page | `escape_cell` on every string from an input file, including breaking autolinks. A hostile-input test covers the comparison, gate, classification, categorical, means and ANOVA reports. Before DR-0038 this was reproduced in the comparison report |
| Denial of service | Oversized or malformed input uses excessive memory or time | Malformed shapes fail with exit 2; deep JSON nesting fails cleanly; the local run has a five-minute timeout; labelling bodies are limited to 1 MiB. Input file sizes are not limited (two 70 MB exports peak at about 420 MB). Residual risk, ticketed |
| Denial of service | A statistic that is slow on large inputs | Cramér's V's interval takes about 22 s at χ² = 100,000; the exact test spends about 5 s before falling back. Ticketed in the release audit |
| Elevation of privilege | `evalid run` in an untrusted checkout | `run` executes the checkout's `node_modules` and its Promptfoo config's `exec:` provider by design. Run it only in trusted checkouts |
| Elevation of privilege | A pull request changes the gate workflow's behaviour | `eval-gate.yml` uses a read-only token, actions pinned by SHA, `persist-credentials: false`, no `pull_request_target`, and untrusted inputs only through `env:`; `GITHUB_OUTPUT` refuses line breaks. The gate's paths stay inside the consumer's repository |
| Elevation of privilege | A report or failed gate is treated as authority to ship a risky change | Evaluation stays separate from approval: the gate reports a verdict and its evidence; overriding a failed gate is the consumer's own review policy |

## Supply chain

- **Runtime:** standard library only; OpenTelemetry is in the `demo` extra (DR-0039).
- **Scanning (DR-0042):** ruff's security rules on every lint; `scripts/security_scan.py` runs Semgrep, zizmor, pip-audit and npm audit through `uvx`, with each tool's own version pinned.
- **Locks:**
  - `uv.lock` resolves every Python package from pypi.org;
  - both npm lockfiles carry integrity hashes and use only the official registry.
- **Dev-only test oracles:** SciPy, statsmodels, NumPy and pyMannKendall.
- **`httpx2`:** the pydantic organisation's successor to `httpx`, used only by the test client.

## Residual risk

- **Escaping has limits:** it removes Markdown and HTML structure, but can't make every renderer safe.
- **Pattern scanning has limits:** it can't recognise arbitrary private text, so readers keep only what each analysis needs.
- **Statistics can be misapplied:** a method can be implemented correctly and still be inappropriate for a construct, sampling design or decision. Reports show assumptions and limits, and human review remains necessary.
- **The demo isn't covered:** this model does not show that the Ollama demo or its gateway are secure.
