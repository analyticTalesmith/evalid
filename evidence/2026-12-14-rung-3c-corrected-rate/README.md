# Rung 3c evidence: judge-corrected pass rate (2026-12-14)

**Claim:** A builder whose suite was scored only by a calibrated judge can see the suite's pass rate corrected for that judge's held-out misses and false alarms. The interval carries the uncertainty of the suite count and of both error rates. The tool refuses to correct with a judge that is no better than chance.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Checks

[checks.txt](checks.txt): 565 tests pass; ruff and pyright strict are clean.

Reference checks (`test_corrected_rate.py`):
- **asht examples:** the five worked examples documented for R asht `prevSeSp` (Lang and Reiczigel 2014), for example Example 1 at 0.349 to 0.372.
- **Point estimate:** the Rogan-Gladen formula.
- **Coverage:** exact coverage by enumerating all three binomials at the DR-0013 label budget (40 reference positives and 80 negatives held out, a 400-case suite) for true failure rates 0, 0.02, 0.05 and 0.10, plus a small holdout (15 and 30). Every case is at or above 94%.
- **Interval shape:** a property test that the limits are ordered inside [0, 1].

Behaviour covered by tests:
- refusal at raw and adjusted Youden's J ≤ 0;
- warnings for a weak judge and an unusual confidence level;
- estimates clipped at 0, with a note that names its quantity;
- all-pass suites (ordered interval; zero width is flagged as not certainty);
- tiny suites (interval widened to contain the point);
- judge labels mapped as in calibration;
- missing judge ratings;
- a suite from another dimension;
- a suite that reuses holdout or calibration cases ([runs.txt](runs.txt) shows the refusal).

## Run

[corrected-rate-report.md](corrected-rate-report.md), on `examples/judge/` (the suite is 400 synthetic plans whose truth the generator knows):

| Pass rate | Value | 95% interval |
|---|---:|---:|
| Judge verdicts as given | 64.5% | [59.7%, 69.0%] |
| Corrected | 65.3% | [55.7%, 73.7%] |
| True (synthetic) | 66.5% | — |

The corrected interval is wider than the apparent one because it carries the uncertainty in the judge's own error rates, measured on only 120 held-out cases.

## Review

The fresh-eyes reviewer confirmed the transcription matches asht line by line and found these problems, all fixed:
- **Inverted intervals:** the interval could come out inverted and outside 0–100% (an all-pass suite gave "100.0% [102.5%, 100.0%]") because each limit was clipped on one side only.
- **Crash:** a raw J just above 0 with an adjusted J of 0 crashed with ZeroDivisionError.
- **Suite dimension:** the suite's dimension was not checked.
- **Reused cases:** a suite reusing holdout cases was accepted, which double-counts them.
- **Wrong note:** the pass-rate note described the failure rate.
- **Thin coverage test:** coverage was one Monte Carlo point that missed the near-zero regime the record claimed.

Ticketed:
- a one-sided limit for all-pass or all-fail suites;
- a comparison of case-type mix between suite and holdout.

## Limits

- The correction assumes the judge errs on the suite at its held-out rates (same version, rubric, prompt and case mix).
- Agreement with the reference is not validity.
- One suite only: no corrected comparison of two versions, and no gate.
