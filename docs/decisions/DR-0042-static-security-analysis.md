# DR 0042: Static security analysis

- **Status:** accepted
- **Date:** 2026-12-18
- **Applies to:** how the code, workflows and locked dependencies are scanned for security faults, and the network boundary of the local model and trace clients.

## Context

The hardening slice (DR-0038) closed the trust boundaries found by reading the code. Nothing yet scanned for the faults a reader misses: shell injection, unsafe deserialisation, dynamic URLs, secrets, injectable workflow expressions or known-vulnerable packages. The owner asked for static application security testing (SAST) after the mutation-testing slice (DR-0041).

## Decision

**Always on, through ruff.** ruff's `S` rules (its implementation of Bandit's checks) are selected for the whole repository, so every `ruff check` and CI run applies them, on Windows and Linux, with no new dependency.
- Tests may assert, use seeded random generators and run fixed argv lists (`S101`, `S311`, `S603` ignored under `tests/`); `shell=True`, hard-coded passwords and partial executable paths are still flagged there. Example generators may use seeded random generators.
- Everywhere else, each exception is marked on its own line with a reason. There are 26 such markers:
  - 14 asserts: the bias and Promptfoo ones narrow types after the input was validated, and the rest are internal invariants;
  - 5 seeded generators;
  - four subprocess calls with fixed argv lists, one of them running `git` from `PATH` in the dev-only smoke script;
  - one URL whose scheme and host are checked;
  - one canary string and one fake temp path in tests.

  A new exception has to be written, and reviewed, line by line.

**On demand, through `uvx`.** `scripts/security_scan.py` runs the heavier scanners. Each tool's own version is pinned, but its dependencies resolve when it runs, and npm is whatever is on `PATH`. None of them becomes a project dependency.
- **Semgrep 1.190.0:** the Python, security-audit, secrets, TypeScript and GitHub Actions packs, with metrics off. The script fails if Semgrep scanned no files, so a clean result can't come from an empty scan.
- **zizmor 1.33.1:** the workflows, with the auditor persona and offline audits only.
- **pip-audit 2.10.1:** every locked Python package, in all groups and extras. It runs `--strict`, so a package it can't audit is a failure.
- **npm audit:** both locked trees, the root one that runs Promptfoo and the labelling page's.

No source code leaves the machine. pip-audit sends the package names and versions to PyPI, and npm audit sends the dependency tree to the npm registry. Semgrep is blocked by Smart App Control on the development machine, so the script runs from WSL or Linux.

**Loopback clients connect only to what was checked.** `eval_platform/loopback.py` holds the one check for endpoints that must stay on this machine. The Ollama client and the trace exporter both use it.
- **What it refuses:** credentials, a path, parameters, a query, a fragment, whitespace, a backslash, and a non-numeric or out-of-range port.
- **What the clients connect to:** the address rebuilt from the checked parts, not the string they were given.
- **How the Ollama client sends:** through its own opener, with no proxy handler and a redirect handler that refuses every redirect.

## Reason

The first scan found one real fault, through a finding that looked routine. Semgrep and Bandit flagged the dynamic `urlopen` in `ollama.py`. The endpoint was already checked to be loopback, so the finding looked like a false positive. Reproducing it showed two ways past that check:
- **Proxies:** `urlopen` honours `HTTP_PROXY` and the system proxy (the Windows registry, macOS settings). With a proxy set, the whole prompt was POSTed to the proxy, and the proxy's reply came back as the model's answer. `urlopen` also caches its opener for the process, so a proxy set once kept applying after it was unset.
- **Redirects:** `urlopen` follows 301, 302 and 303 redirects. A 302 from the loopback port sent the client to another host, and that host's reply came back as the model's answer. urllib already refuses 307 and 308 for a POST.

Private data may only go to local models, so both broke a hard rule.

The fresh review found a third, smaller gap. The old check parsed the URL but connected with the raw string, and never read the port. So `http://localhost:abc` or `http://localhost:11434;x` passed the check and then crashed with an `InvalidURL` that the gateway didn't turn into "unavailable". `http://localhost:evil.example:80` passed too. No case reached another host, but the check and the connection disagreed about the address.

**What the tests show.** `tests/test_ollama_network_boundary.py` has 25 tests. 17 exercise the Ollama client and were each run alone against the old client:
- **14 fail:** proxies from `HTTP_PROXY`, `http_proxy` and the system proxy; 301, 302 and 303 redirects; and the bad endpoints.
- **3 pass, as expected:** 307 and 308, which urllib refused anyway, and a path, which the old check already refused. They stay as guards against future changes.

The other 8 cover the rebuilt URL and the trace endpoint.

**Everything else the scanners reported was a false positive or by design:**

| Scanner | Finding | Disposition |
|---|---|---|
| ruff `S`, Bandit | 14 asserts in `src` | Traced through the CLI and readers: each is backed by a required flag, a column check, a blank-cell refusal or an empty-input guard, or is an internal invariant. Under `python -O`, each is followed by a dereference that would fail loudly; none lets bad input through. Marked inline. |
| ruff `S`, Bandit | `random.Random` in 5 places | Seeded Monte Carlo, bootstrap and a per-rater case order: reproducibility, not secrecy. Marked inline. |
| ruff `S`, Bandit | `subprocess.run` in the Promptfoo runner and the smoke and scan scripts | Fixed argv lists, no shell. `node` and the scanners come from `shutil.which`; the dev-only smoke script runs `git` from `PATH`. Marked inline. |
| zizmor (auditor persona) | No concurrency limit on `ci.yml`; unnamed jobs | Fixed. Superseded pull-request runs are cancelled, but runs on `main` are not, so every merged commit keeps a result. The job names keep today's check names. |
| pip-audit, npm audit | None | 91 locked Python packages; the root npm tree (Promptfoo) and the labelling page's. The runtime install has no dependencies. |
| Semgrep | Only the `urlopen` above | 612 files at the base commit, 626 after. |

**The scan is checked to be live.** A planted file with `shell=True`, `eval`, `pickle.loads`, `yaml.load`, a dynamic `urlopen`, a hard-coded password and an assert drew all seven from ruff's `S` rules and four from Semgrep.

## Alternatives

- **Bandit as a dependency:** rejected. ruff's `S` rules implement Bandit's checks and run in the lint that already gates every change.
- **Semgrep, zizmor and pip-audit as dev dependencies:** rejected for now. Semgrep is large and doesn't run on the Windows machine. `uvx` with the tool's version pinned reproduces the results without adding to the lock.
- **CodeQL:** not used. Its licence covers private repositories only with GitHub Advanced Security, and its GitHub integration needs Actions, which are off. It fits once the repository is public.
- **Ignoring `S101` everywhere:** rejected. Inline markers keep each assert in production code a choice that review sees.
- **Running the suite under `python -O` to show asserts aren't validation:** rejected. `-O` strips the tests' own asserts too, so it would pass vacuously. The asserts were traced by hand instead.
- **Cancelling superseded runs on every branch:** rejected. Intermediate commits on `main` would never get a CI result.

## Results

- **Fixed:** one real fault, the model client's proxy and redirect handling, and one check/connection mismatch, both in the Ollama client and the trace exporter.
- **Scanners:** all clean after the fixes, on Ubuntu.
- **Ubuntu:** the full suite, ruff, format and pyright all pass, and the wheel smoke test passes.
- **Windows:** the full suite passes, apart from the symlink tests and the Hypothesis files that Smart App Control blocks. The wheel smoke test and lock check pass.

The counts are in the evidence folder.

## Limits and follow-ups

- **Pattern scanners only find known patterns.** They can't show the code is secure, only that these rules found nothing.
- **zizmor's online audits** (known-vulnerable actions, impostor commits) need a GitHub token and weren't run.
- **Unverified:** the demo's OpenTelemetry gRPC exporter probably honours `grpc_proxy`, `https_proxy` or `http_proxy`, since grpc-core does. Its endpoint is now checked like Ollama's, and spans carry metadata only. Disabling the proxy (`grpc.enable_http_proxy=0`) is ticketed.
- **Response size:** the model client reads the whole response into memory. Bounding it is ticketed.
- **Not in CI:** `scripts/security_scan.py` runs by hand until Actions are enabled.
