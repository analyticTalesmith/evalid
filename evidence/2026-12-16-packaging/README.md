# Evidence: packaging for a local release (2026-12-16)

**Claim:** a wheel built from this repository installs with no dependencies, carries the labelling page, and behaves as a checkout does; its exit codes let CI tell a crash from a blocked gate ([DR-0039](../../docs/decisions/DR-0039-local-release-packaging.md); findings M3, M4, M5 without the licence, M6, S2, S6 and S8 of the [local release audit](../../docs/quality/2026-12-15-local-release-audit.md)).

**State:** verified locally on Windows, with two gaps listed below.

## Smoke run

[smoke.txt](smoke.txt): `scripts/smoke_wheel.py` builds the wheel and sdist, installs the wheel offline into a fresh environment and runs it. It also copies only the tracked files, as a fresh clone has them, and checks that an editable install works there and that a wheel build without the page is refused.

What changed against the audit's own build:
- **The wheel** carries the labelling page (0 page files before).
- **The sdist** has 158 files, down from 1,109.
- **The core install** is 1 package, down from 14.
- **`--version`** works (it exited 2 before).

## Checks

[checks.txt](checks.txt): ruff, ruff format, pyright strict and the lock check are clean. The suite passes, with three files left out: see below. `tests/test_packaging.py` holds 17 tests for this slice, each seen failing first.

## Not verified here

- **Property-based tests:** this machine's Windows Application Control policy started blocking Hypothesis's compiled module (`_native.cp314-win_amd64.pyd`, unchanged since 12 December) during this session. `tests/test_agreement.py`, `test_corrected_rate.py` and `test_thresholds.py` import Hypothesis, so they can't load here. Their last full run, with this slice's packaging changes not yet made, passed with the rest of the suite (1,526 tests). This slice doesn't touch the code they test, but they are unverified until the policy allows the file again or CI runs on Linux.
- **The installed console script:** the same policy blocks the fresh environment's `eval-platform.exe`, so the smoke run calls `eval_platform.cli:main` through Python. A CI job that runs it on Linux and Windows is ticketed for when Actions are enabled.
