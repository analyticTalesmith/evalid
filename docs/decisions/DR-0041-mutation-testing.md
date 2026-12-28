# DR 0041: Mutation testing for the statistics and hardening code

- **Status:** accepted
- **Date:** 2026-12-16
- **Applies to:** the test suite's ability to catch faults nobody wrote a test for, in the code where a silent fault costs most.

## Context

Every test so far was checked one way: it fails without the code it was written for (test-first, or run against the previous commit). That shows each test catches its own bug. It doesn't show the suite catches the bugs nobody thought of, such as a `<` that should be `<=` in a bound, or a confidence level used the wrong way round. Mutation testing measures that: it makes many small changes to the code and reports each change no test notices (a surviving mutant).

The owner asked for a standard tool rather than a home-made script. Cosmic Ray, the maintained tool that runs natively on Windows, was installed and tried; Smart App Control on the development machine blocks its launcher and SQLAlchemy's compiled module, which it needs. mutmut needs `fork()`, so it runs on Linux only. Development moved to WSL 2 Ubuntu on the same day for the same reason.

## Decision

- **mutmut 3, as a Linux-only dev dependency** (`sys_platform != 'win32'`, below 4), so Windows installs are unchanged.
- **Scope:** the statistics behind ship decisions (`analyzer`, `paired`, `decision`, `pass_rate`, `bounds`, `independent`, `categorical`, `means`, `anova`, `distributions`, `multiplicity`) and the hardening code (`gate_config`, `gate_outputs`, `markdown_text`, `report_text`), set in `[tool.mutmut]`.
- **Triage:** each surviving mutant is one of:
  - **a real gap:** a test is added, and it must kill the mutant;
  - **equivalent:** the change can't alter behaviour (for example, a guard another check already covers);
  - **unreachable in practice:** it alters behaviour only on an exact floating-point tie, or on inputs a sweep found unreachable; this is evidence, not proof, so it is labelled apart from equivalent;
  - **not worth a test:** the change alters only something no user or decision depends on, such as the wording of an internal assertion;
  - **killed by timeout:** the mutant loops; the timeout counts as caught.

  Every gap row is then checked against a fresh full run, so the tables record kills mutmut observed, not kills the test's author expected.
- **Set aside by rule, without a row:** prose and layout wording in reports, error messages replaced by `None`, and `encoding=`/`newline=` mutants. Report sentences that carry a number, a verdict or a key are pinned; the rest of the wording is not, so a wording edit stays a wording edit. Encoding mutants are no-ops on Linux, so they are applied by hand on Windows and must fail a test there.
- **One test is deselected under mutmut:** the workflow test that runs the gate in a separate `--no-dev` environment, where mutmut's instrumented code cannot import mutmut. It still runs in the normal suite.
- **Not a gate:** the run is a periodic audit, not part of `pytest` or CI. A mutation score is a measure of the suite, not a target; chasing 100% invites tests written to the mutant rather than to behaviour.

## Reason

- **The standard tool:** mutmut is the most used Python mutation tester and is maintained (3.10.0, December 2026); its results are familiar to reviewers.
- **Where it pays:** a wrong p-value, interval or verdict misleads a ship decision silently, and the hardening code is a security boundary. Mutating the whole of `src/` would mostly report report-wording mutants.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Cosmic Ray on Windows | Runs on the owner's OS | Blocked by Smart App Control on this machine; working around it is the owner's security call |
| A standard-library mutation script | No dependency | Unfamiliar to reviewers; reinvents a maintained tool |
| Mutate all of `src/` | Complete | Hours of runtime, dominated by report-wording mutants |
| Run in CI as a gate | Continuous | CI is disabled; a score target invites gaming |

**Rejected:** the home-made script, because the owner asked for a standard tool and one runs in WSL.

## Results

The first run caught 80.1% of 5,188 mutants (1,019 survived). After triage, 371 gaps closed and 639 rows recorded, the final run caught 89.4% (552 survived), and no mutant the first run caught survives it. No mutant exposed a bug in the shipped code. Details, triage tables and checks: [evidence/2026-12-16-mutation-testing/](../../evidence/2026-12-16-mutation-testing/README.md).

- **Boundary convention:** the tests pin that a limit exactly on zero or on minus the margin does not clear it; recorded in the DR-0037 amendment of 2026-12-16.
- **Follow-ups (ticketed):** `chi2_quantile`'s lower-tail precision below about 1e-8; the unreachable final block of `_freeman_halton`; a performance guard for the exact test; a per-test timeout.
