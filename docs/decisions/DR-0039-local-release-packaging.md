# DR 0039: Packaging for a local release

- **Status:** accepted
- **Date:** 2026-12-16
- **Applies to:** the packaging slice of the [local release audit](../quality/2026-12-15-local-release-audit.md) (M3, M4, M5 without the licence, M6, S2, S6, S8). Amends the labelling tool of DR-0017 and the telemetry setup of the cycle-0 demo.

## Context

The platform runs from a checkout with `uv run`. The audit built the wheel and sdist and installed them in a clean environment, which no test had done before. It found that an installed copy differs from a checkout in ways that fail quietly:
- the labelling page is built by npm into a gitignored folder, so Hatch leaves it out of the wheel, and an installed `eval-platform label` serves the API with no page and no error;
- any unexpected exception exits 1, the same code as "gate blocked", so a crash in a CI gate reads as a deliberate block;
- there is no `--version`;
- the sdist carries 1,109 files, including caches, evidence and tests;
- 11 of 14 installed packages are OpenTelemetry and gRPC, which only the separate Ollama demo uses;
- `run` needs the repository's `node_modules` and `evals/`, and the missing-extra message tells a wheel user to run `uv sync`.

## Decision

- **The wheel carries the labelling page.** Hatch includes `adapters/labelling_web/` as a build artifact. A build hook (`hatch_build.py`) stops a wheel or sdist build when the page hasn't been built. It skips editable installs, so `uv sync` works in a fresh clone; there `label` refuses to start until the page is built, with the npm command to run, so a wheel can't ship without it. The Python build never runs npm itself.
- **`label` refuses to start without its page.** If `labelling_web/index.html` is missing, the command exits 2 and says how to build it, instead of serving the API alone.
- **Exit codes are a contract:**

  | Code | Meaning |
  |---|---|
  | 0 | Success, including a gate that passes |
  | 1 | A gate or `--gate` blocked: the result, not the tool, failed |
  | 2 | The input or command line was refused (a usage or data error) |
  | 3 | An internal error: a bug in the platform. The message asks for a report and names the exception type, never input content |
  | 130 | Interrupted (Ctrl+C) |

- **`eval-platform --version`** prints the installed version from the package metadata.
- **The sdist lists what it includes:** `src/` (with the built labelling page, so a wheel built from the sdist carries it), `hatch_build.py`, the README, the changelog, the licence once chosen, and `pyproject.toml`. Each entry is anchored to the root, because Hatch matches a bare name at every depth. Tests, evidence, docs, examples and caches stay in the repository; the tests read examples and docs, so they couldn't run from an sdist anyway.
- **The version is `0.2.0.dev0`** until a release is cut, so a build with these changes can't be mistaken for 0.1.0.
- **The core install has no dependencies.** OpenTelemetry moves to a `demo` extra used by `eval-platform-demo`, which says how to install it when it is missing. The repository's dev group keeps it, because the Promptfoo provider traces its model calls. Every extra gets an upper bound at the next major version, or the next minor for 0.x packages.
- **`run` is a repository command.** Its help and the README say so; a wheel user compares exports made elsewhere. Missing-extra messages name both `pip install "eval-platform[labelling]"` and `uv sync --extra labelling`.
- **A smoke test checks the installed package.** `scripts/smoke_wheel.py` builds the wheel and sdist, checks their contents, installs the wheel offline into a fresh environment, and runs `--version`, `--help`, `compare` on test exports, and checks the labelling page is present. It runs locally today; a CI job for Linux and Windows is ticketed for when Actions are enabled, since it needs a pinned Node setup step the workflows don't have yet.

## Reason

- **Fail at build, not at use:** a missing page found when someone first opens the tool costs more than a refused build.
- **Distinct exit codes** let CI tell a blocked change from a broken tool, which is what a gate is for.
- **A dependency-free core** installs offline, quickly, and without native wheels such as grpcio, and has a smaller supply-chain surface.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Build hook that requires a prebuilt page, plus `artifacts` (chosen)** | Python builds need no Node; a wheel can't ship without the page | Building a wheel is two commands |
| Run `npm run build` inside the build hook | One command | Every Python build needs Node and network access to npm |
| Commit the built page | No build step | Generated code in history; it drifts from its source |
| Serve the API alone when the page is missing | Nothing to refuse | The failure the audit found: a tool that looks broken |
| Keep exit 1 for every error | No change | A crash in CI reads as a deliberate block |
| Keep OpenTelemetry in the core | The demo works out of the box | 20 MB and native wheels for every user, for one demo |

## Consequences

- Building a wheel needs `npm ci` and `npm run build` in `labelling-ui/` first.
- `pip install eval-platform` no longer installs OpenTelemetry; `eval-platform-demo` needs `eval-platform[demo]`.
- Scripts that treated any non-zero exit as "blocked" still work; scripts that tested for exactly 1 on a crash get 3.
- Still open, as owner decisions: the licence (no `LICENSE` file until it is chosen) and whether to publish beyond a local wheel.

## Revisit when

The platform is published to a package index, or the labelling page gains a server-side build step.

## Amendment (2026-12-21): MIT license

The maintainer chose the MIT license. `LICENSE` holds the standard MIT text, `pyproject.toml` declares `license = "MIT"` as an SPDX expression with `license-files = ["LICENSE"]`, and the sdist includes the file.

- **Why MIT:** the most widely recognized permissive license, short enough to read in full, and compatible with every dependency in the lock.
- **Rejected alternative:** Apache-2.0, which adds an explicit patent grant and a NOTICE convention; the patent grant matters little for a statistics tool with no patented methods, and its length adds review cost for readers.
- Publishing beyond a local wheel is still an open owner decision.

