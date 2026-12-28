# US-06 evidence: reject option and open-set classification (2026-12-15)

**Claim:** a declared classification task can also declare two labels that are not classes ([DR-0033](../../docs/decisions/DR-0033-reject-option-and-open-set.md)):
- **`--reject-label`:** a prediction meaning the classifier abstained (handed off). It is never a reference. Reported as coverage and selective accuracy (Chow's reject option), and rejections by reference class.
- **`--unknown-label`:** a reference and a prediction meaning the case belongs to none of the classes (open-set classification). Reported as unknown detection (sensitivity, specificity and PPV) and known-class accuracy.

Both work for binary and multiclass tasks, in `classification report` and `classification compare`.

**State:** verified locally on Windows.

## Checks

[checks.txt](checks.txt): 1,369 tests pass; ruff and pyright strict are clean.
- **Identity:** accuracy = coverage × selective accuracy, asserted directly.
- **Kappa and MCC with both labels and an invalid prediction:** match statsmodels' kappa and a NumPy covariance form of Gorodkin's MCC.
- **Edge cases tested:** the reject label never predicted (coverage 100%); everything rejected (selective accuracy "(no cases)"); no out-of-scope references (detection without cases); a reference equal to the reject label (refused).
- **Binary tasks:** when a negative-class case is rejected or called unknown, the negative class's row is shown, in both runs of a comparison. Otherwise one-vs-rest would count it as a true negative for the positive class and hide it.
- **No published worked example:** none was found that prints coverage, selective accuracy or open-set detection from a confusion matrix. These are counts and exact binomial intervals already checked against SciPy (DR-0032).

## Run

[run.txt](run.txt) and [router-open-set-report.md](router-open-set-report.md), from [`examples/classification/`](../../examples/classification/README.md). A four-way router may hand a request to a human, and meets 40 out-of-scope requests:
- **Reject option:** coverage 91.1% [87.1%, 94.1%]; selective accuracy 84.3% [79.3%, 88.6%]; overall accuracy 76.8%, their product.
- **Open set:** 26 of 40 out-of-scope requests caught (sensitivity 65.0% [48.3%, 79.4%]); 8 of 240 in-scope requests turned away (specificity 96.7%); 9 out-of-scope requests routed to billing.
- **Refusals (exit 2):** a reject label that is also a class; the same label for reject and unknown; a reference equal to the reject label.

## Review

A fresh reviewer found the following, all fixed in 5675368:
- **Binary tasks hid negatives:** a negative case called unknown was scored as a true negative, and the negative row was hidden. In a comparison where one run rejected, the class tables differed in shape.
- **Wording:** the report wording predated the new labels, and the DR called known-class accuracy "closed-set accuracy", which in the open-set literature means something else.
- **Tests:** several behaviours were unpinned.

The fix itself first showed the negative row when an out-of-scope case was correctly called unknown; a test caught it.
