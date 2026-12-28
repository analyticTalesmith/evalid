# DR-0006: Standard-library statistics at runtime; SciPy and statsmodels as test oracles

- **Status:** accepted
- **Date:** 2026-12-13
- **Applies to:** statistics package dependencies and verification

## Decision

Runtime statistics stay in the Python standard library (`math`, `statistics`, `random`). SciPy and statsmodels are **development-only** dependencies used in tests as reference implementations: every method is checked against them (or against a published worked example) within a stated tolerance. Where neither has the method, tests use a published worked example or a Monte Carlo coverage check.

## Reason

The methods in rungs 1–3 (score intervals, exact binomial tails, bootstrap, κ, power formulas) are short and fully specifiable, so hand-written code stays readable and installs anywhere with no compiled wheels. Independent, widely used libraries are better oracles than recalled textbook numbers. Keeping them out of runtime keeps the consumer install small for the reusable workflow.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| SciPy/statsmodels at runtime | Less code to write; more methods available | Heavy compiled install for every consumer; core logic hidden in a library |
| Standard library only, tests from recalled published tables | No new dependencies at all | Easy to mis-transcribe reference values; weaker verification |
| **Standard library runtime, libraries as test oracles** | Small runtime, strong independent checks | Two dev dependencies; tests need their wheels for the running Python |

## Consequences

- `uv sync` installs SciPy and statsmodels in the dev group only.
- Reference tests live in `tests/test_reference_*.py` and name the oracle and tolerance.

## Revisit when

A method needs numerical machinery that is impractical to write and check by hand (for example IRT estimation); then reconsider a runtime dependency for that module only.
