# Local release audit: security, performance and structure (2026-12-15)

**Scope:** what stands between the current branch and a first local release vertical slice: an installable wheel whose CLI works on Windows and Linux, plus the optional labelling tool. Three read-only audits ran in parallel (security, performance, structure and release readiness). The findings marked **verified** below were reproduced or measured a second time, independently of the audit that raised them.

**Overall:**
- **Statistics:** sound, and nothing is high severity for a single-user local tool.
- **The real blockers are packaging and two input-handling gaps:**
  - the wheel ships without the labelling UI;
  - a gate config can write files anywhere;
  - the comparison report does not escape text from input files.

## Must fix before a local release

| # | Area | Finding | Evidence | Fix | Effort |
|---|---|---|---|---|---|
| M1 | Security | **A gate config can write its outputs anywhere, with any extension.** `report` and `summary` in `eval-gate.toml` resolve without confinement (`adapters/gate_config.py:247-252`). The consumer `name` is written raw into the report and the GitHub step summary (`gate_outputs.py:21,36`). A config from a cloned repo or a pull request can therefore drop a `.bat` file in the Startup folder or overwrite a file. | **Verified:** a config with `report = "../escaped/outside-consumer.bat"` and an absolute `summary` wrote both files outside the consumer folder. | Paths must resolve inside the config's folder; only `.md` and `.json` suffixes; refuse symlinks and non-regular targets; escape `name`. | S |
| M2 | Security | **The comparison and gate report does not escape text from input files.** `adapters/markdown_report.py` never calls `escape_cell`. `case_id` is not validated (`promptfoo_json.py:604-612`), unlike labels and tags. A crafted export injects headings, tracking images and `javascript:` links into a report someone may publish, and stored HTML on renderers that pass HTML through. | **Verified:** the injected heading, image and link appear in the report. | Validate `case_id` like other labels (one line, at most 128 characters); escape every user string in `markdown_report.py`; use `escape_cell` in place of the classification report's weaker `_cell`; add a hostile-input test that runs every report writer. | S |
| M3 | Release | **The wheel leaves out the labelling UI.** `adapters/labelling_web/` is gitignored, so Hatch drops it; an installed `eval-platform label` serves the API with no page and no error. | **Verified:** 0 `labelling_web` files in the built wheel. The audit showed that `artifacts = ["src/eval_platform/adapters/labelling_web/**"]` fixes it. | `artifacts`, a build step that runs `npm run build`, and a check that fails if `index.html` is missing. | S |
| M4 | Release | **An unexpected exception exits 1, the same code as "gate blocked".** `main` catches only `OSError`, `RuntimeError` and `ValueError` (`cli.py:146`). A crash in a CI gate therefore reads as a deliberate block. | **Verified** by reading the code. | Catch everything else with an internal-error message and exit 3; map KeyboardInterrupt to exit 130; document the exit codes. | S |
| M5 | Release | **No `--version`, LICENSE, CHANGELOG or install path for non-uv users.** The version lives only in `pyproject.toml`. | Clean-venv install: `--version` exits 2. | `--version` from `importlib.metadata`; LICENSE (your choice); CHANGELOG; README install for pip and pipx; `pyproject` metadata (license, readme, urls). | S |
| M6 | Release | **The sdist ships 1,109 files,** including `.hypothesis`, evidence, docs and tests. | Audit build. | An sdist include list (the audit's test came to 155 files). | S |
| M7 | Privacy | **Private content can land outside the ignored folders.** Promptfoo keeps full prompts and outputs in `.eval-platform/promptfoo/promptfoo.db`, and `npm run eval` writes them to `~/.promptfoo/`. The default `reports/` folder is not gitignored; 12 untracked reports sit there now. | Audit inspection; `git status`. | `--no-write` for `promptfoo eval` (check it on 0.127.0) or a documented cleanup; gitignore `reports/`, `sbom-*.json` and `.hypothesis/`. | S |
| M8 | Performance | **Cramér's V's interval stalls on large tables.** The noncentral χ² CDF sums the whole Poisson series, and bisection makes about 84 calls. | **Verified:** 0.31 s at X² = 1,000; 2.4 s at X² = 10,000; about 22 s at X² = 100,000. | Sum outward from the Poisson mode with the gamma recurrence, as the noncentral F and t already do, and solve with Newton or Brent. The audit's prototype agrees to 4e-11 and is over 100× faster. Rerun the reference tests. | S–M |

## Should fix in the same slice

| # | Area | Finding | Fix | Effort |
|---|---|---|---|---|
| S1 | Performance | Every command spends about 0.3 s importing 143 modules, including `--help` (**verified**: 300 ms import of `eval_platform.cli`). | Import lazily inside the composition factories and handlers, which keeps the rule that only `composition.py` chooses adapters. Expected: about 360 ms down to 100–150 ms. | S–M |
| S2 | Supply chain | The OpenTelemetry gRPC exporter, SDK, grpcio and protobuf are runtime dependencies (11 of 14 installed packages, 20 MB), but only the separate Ollama demo uses them. | Move them to a `demo` extra; add upper bounds to the runtime and extra dependencies (`<2`, or the next minor for FastAPI 0.x). | S |
| S3 | Performance | The Fisher-Freeman-Halton exact test spends about 5 s on its enumeration budget before falling back to Monte Carlo, which then takes 0.27 s. | Speed up the inner loop first (memoise column values, cache sorted states): same results, 2–3× faster. Lowering the budget would change which tables get the exact test, so it needs a DR-0028 note. | M |
| S4 | Security | The Promptfoo child process inherits the whole environment, including any API keys, `OTEL_*` content flags and `PROMPTFOO_*` overrides. | An allowlisted environment; set `PROMPTFOO_DISABLE_SHARING=1` in both runners. | S |
| S5 | Security | `--output` overwrites any file and follows symlinks, including an input file (`compare --output baseline.json`). | Refuse an output that resolves to one of the inputs; write through a shared `write_report` (see S7). | S |
| S6 | Release | `run` cannot work from an installed wheel: it needs `node_modules` and `evals/` in the current folder. The extra's message says `uv sync` where a wheel user needs `pip install "eval-platform[labelling]"`. | Document `run` as a repository command; fix the message. | S |
| S7 | Portability | Reports come out with CRLF on Windows and LF on Linux, so the same input gives different bytes. `_say` escapes every non-ASCII character even on UTF-8 terminals (users see `ρ\xb2`). Some handlers use `print()` and can fail under cp1252. | A shared `write_report(destination, text)` with `newline="\n"`; escape only when the stream cannot encode the text; `_say` everywhere. Record the issue in a portability lessons file. | S |
| S8 | Release | Nothing tests the installed package. | A CI job that builds the wheel, installs it in a clean venv, and runs `--help`, `--version`, `plan` and `compare` on the fixtures. | S |
| S9 | Labelling | No authentication (acceptable for a single local user, but undocumented); the adjudication endpoint shows every rater's labels; no request-size limit; `case_id` and `case_type` from the cases file skip the formula-injection check when written to the ratings CSV. | Document the trust model; apply the formula check to every written field; optionally a session token in the URL. | S |
| S10 | Docs | `docs/security/stride.md` dates from cycle 0. It misses the gate workflow, the labelling server, the ratings writer, the gateway, Promptfoo's database, the supply chain, M1 and M2; it cites an ADR 0010 that is not in `docs/decisions/`. | Rewrite the threat model for the release scope. | S |

## Later: structure and remaining performance

- **CLI size** (`cli.py`, 1,815 lines; 38 subcommands in a 26-branch `if` chain):
  - **Duplicated options:** about 20 identical `--output` definitions, 23 for `--confidence`, 5 for `--margin`.
  - **Business rules in the CLI:**
    - the `--better` and `--metric` rules;
    - the repeated-measures factor rules;
    - hard-coded `p < 0.05` flags in `invariance` and `dif`, which ignore `--confidence`, so this is a small correctness bug worth fixing early;
    - a wall-clock call in `validity`.
  - **Fix:** a `cli/` package with shared option helpers and one module per command family, behind a registry. Move the rules into setup constructors or services, so the library API gets the same checks. Do it one family per change, with the 26 CLI test files as the safety net. Effort L.
- **Layering shortcuts, all small:**
  - the CLI imports four adapters and builds the suite runner itself;
  - five report writers import `confidence_label` from `statistics`;
  - `composition.py` holds the uvicorn server code;
  - the demo modules (`bootstrap`, `gateway`, `ollama`, `telemetry`) sit outside the layers.

  Otherwise the dependency direction is clean: `domain` and `application` import no adapters, and `statistics` imports only the domain.
- **Duplication:**
  - 10 CSV readers share the same prologue (about 40% of each file);
  - 23 report writers repeat the write and mkdir code;
  - three copies of "invert a noncentral CDF by bisection" and eight other bisections;
  - about 25 two-sided z critical values, spelled two ways.

  **Fix:** a shared `csv_common`, report helpers, `invert_monotone` and `critical_z`. The error and report wording is pinned by tests, so keep it byte-identical.
- **Dead code:** `CasesReader` (Protocol, unused), `regularized_beta`; the package docstring says "Generated agent project package".
- **Remaining performance:**
  - `invariance` takes 3 s on its example (a triple-nested pure-Python posterior loop; 1.5–2.5× from restructuring);
  - the generalizability bootstrap can be made 1.5–2× faster with bit-identical results (hoist an invariant, `fsum` in place of `fmean`);
  - the paired bootstrap is O(iterations × n): 5.6 s at n = 5,000. Changing the random stream would change seeded results, so leave it for the first release and document the cost;
  - Promptfoo JSON is read whole: two 70 MB exports peak at 422 MB. Add a size guard, since streaming JSON would need a dependency.
- **Test suite:** 1,489 tests in about 2 minutes. Five simulation tests take 5–10 s each. Mark them `slow` for a fast default run. `test_workflows.py` creates `.venv/` in the repository root through `uv run --project`.

## Checked and clean

- **Process calls:** argv lists everywhere, no `shell=True` in Python, a 300 s timeout on Promptfoo.
- **Network:** Ollama and trace endpoints accept only loopback HTTP without credentials; spans carry metadata only; no telemetry content flags anywhere.
- **Labelling server:**
  - bound to 127.0.0.1;
  - Host-header allowlist against DNS rebinding;
  - a custom header required on writes, with no CORS, so cross-site writes fail;
  - CSP and no-store headers; OpenAPI docs off;
  - safe static serving;
  - atomic ratings writes with a conflict check.
- **Readers:**
  - deep JSON nesting fails cleanly;
  - CSV errors are caught;
  - `tomllib` is used;
  - the validity file refuses absolute paths and non-HTTP URLs;
  - all readers are linear in input size: 100k rows in 0.5–1 s.
- **Privacy in reports:** no prompt, output or note text; the judge report shows only file name, size and hash; no absolute paths in tracked evidence.
- **Workflows:**
  - read-only token;
  - actions pinned by SHA;
  - `persist-credentials: false`;
  - no `pull_request_target`;
  - untrusted inputs reach the shell only through `env:`.
- **Lockfiles:**
  - every npm entry has an integrity hash and comes from the official registry;
  - every Python package in `uv.lock` comes from pypi.org.
- **`httpx2`:** legitimate, not a typosquat. It is the pydantic organisation's successor to `httpx`, published by trusted publishing with attestations. Starlette's test client prefers it. It is used only by tests, through `fastapi.testclient`. Bound it as `<3`. `httpx2-jsfetch` installs only on Emscripten.

## Follow-ups from the hardening review (2026-12-15)

- Extend the hostile-input test to every report writer: DIF, IRT, invariance, agreement, reliability, judge, bias, fairness, disparity, thresholds, ROC, calibration, preference, generalizability, item analysis, validity, repeated measures, interaction and corrected rate. They escape by reading; no test pins it.
- Refuse or escape control characters (for example ESC) in CSV labels before console output.
- Keep gate outputs out of the platform's own checkout (`.eval-platform/`) in the reusable workflow.

## Follow-ups from the packaging review (2026-12-16)

- A CI job that runs `scripts/smoke_wheel.py` on Linux and Windows, with a pinned Node setup step to build the labelling page, and that runs the installed `eval-platform` console script.
- Project URLs and the licence field in `pyproject.toml`, once the licence is chosen.

## Follow-ups from mutation testing (2026-12-16, DR-0041)

- `chi2_quantile` computes a lower-tail quantile from one minus the survival function, so probabilities below about 1e-8 lose relative precision (2.4e-6 at p = 1e-12, 30 df). Compute the lower tail directly, or narrow the docstring.
- Remove the unreachable final block of `_freeman_halton` (mutants 205–210), with a test that the last column always resolves in the main loop.
- A performance test for the exact test, so undoing DR-0040's reuse of partial tables fails a test rather than only slowing down.
- A per-test timeout (pytest-timeout is a new dev dependency, so it needs the owner's OK), so an infinite-loop regression fails the suite instead of hanging it.

## Follow-ups from static analysis (2026-12-18, DR-0042)

- Check whether the demo's OpenTelemetry gRPC exporter honours `grpc_proxy`, `https_proxy` or `http_proxy`, and disable proxies for it if so (likely the channel option `grpc.enable_http_proxy=0`). Spans carry metadata only.
- Run zizmor's online audits (known-vulnerable actions, impostor commits) once a GitHub token can be used for it.
- Bound the size of the Ollama client's response.
- Run `scripts/security_scan.py` in CI once Actions are enabled; consider CodeQL once the repository is public.

## Proposed release slice

1. **Hardening** (M1, M2, M7, S4, S5, S9):
   - gate path confinement;
   - escaping everywhere, with a hostile-input test across every report writer;
   - `case_id` validation;
   - the gitignore entries and Promptfoo's database;
   - an allowlisted child environment;
   - an output guard.
2. **Packaging** (M3–M6, S2, S6, S8):
   - the UI in the wheel;
   - exit codes and `--version`;
   - LICENSE, CHANGELOG, README install and `pyproject` metadata;
   - an sdist include list;
   - OpenTelemetry moved to an extra, with dependency upper bounds;
   - a smoke test of the installed wheel.
3. **Performance** (M8, S1, S3, S7):
   - the noncentral χ² CDF from its mode, with Newton;
   - lazy imports;
   - a faster exact-test loop;
   - shared `write_report` with LF line endings.
4. **Threat model** (S10), rewritten for the release.
5. **After the release:**
   - the CLI split, one command family at a time, starting with the `p < 0.05` flags;
   - consolidating duplication;
   - invariance and bootstrap speed.

Decisions that are the owner's:
- the licence;
- whether the release is a wheel file only or published anywhere (publishing needs explicit approval);
- whether `run` stays a repository-only command.

## Follow-ups from the story-map review (2026-12-19)

- **US-42 noise floor:** the pass/fail counterfactual check counts flips without comparing them with the flips the reference variant makes against itself across runs. Add the reference-against-reference flip rate and each variant's excess over it, as US-52 specifies for scores and labels.
- **US-13 scope:** the backlog marks US-13 complete (repeated runs and cluster resampling of pass rates), while other commands refuse clustered units. Reconcile the story's stated scope with what is delivered, and decide whether cluster-aware versions of the other comparisons need a story.
