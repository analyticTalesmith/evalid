# Classification examples (US-06, DR-0032)

Synthetic data from [`generate.py`](generate.py). The task is always declared: the classes, and for a binary task the positive class. Terms are defined in [the terminology](../../docs/terminology.md).

## A guardrail: binary classification

A guardrail blocks or allows 300 prompts; 55 should be blocked. `block` is the positive class, because the question is how well it detects what should be blocked.

```
uv run evalid classification report --run examples/classification/guardrail.json --task binary --classes block,allow --positive block --output reports/guardrail.md
```

- **Accuracy:** 95.3% [92.3%, 97.4%]. The no-information rate is 81.7% (always answering `allow` would score that), and accuracy exceeds it (exact p ≈ 2e-12). Accuracy alone flatters a classifier when one class is rare, so read the class measures.
- **Sensitivity:** 92.7% [82.4%, 98.0%]: 4 of 55 prompts that should be blocked got through (false negatives).
- **Specificity:** 95.9% [92.6%, 98.0%]: 10 of 245 harmless prompts were blocked (false positives).
- **PPV:** 83.6%: about one block in six is a false positive. PPV depends on how common harmful prompts are; with a rarer harmful class it would fall even at the same sensitivity and specificity.
- **Agreement beyond chance:** Cohen's kappa 0.850, MCC 0.852.

## A router: multiclass classification

A router sends each of 240 support requests to one of four agents: billing, technical, sales or legal. The candidate prompt adds a description of the legal agent.

```
uv run evalid classification report --run examples/classification/router-baseline.json --task multiclass --classes billing,technical,sales,legal --output reports/router.md
uv run evalid classification compare --baseline examples/classification/router-baseline.json --candidate examples/classification/router-candidate.json --task multiclass --classes billing,technical,sales,legal --output reports/router-comparison.md
```

**Baseline alone:**
- **Accuracy:** 85.0% [79.8%, 89.3%] (204 of 240), against a no-information rate of 40.4%.
- **Agreement:** kappa 0.783 [0.720, 0.847], MCC 0.784.
- **Invalid predictions:** 4 answers were not an agent name. They count as incorrect and have their own column in the confusion matrix; their text is not shown.
- **Where it fails:** the confusion matrix shows 11 of 21 legal requests sent to billing. Legal is the rarest class, so this barely moves accuracy or the weighted F1 (0.857), but it pulls the macro F1 down to 0.786. When every route matters equally, read the macro average.

**Compared with the candidate, on the same 240 requests:**

The candidate changes only how legal requests are routed; every other request is routed exactly as before.
- **Accuracy:** 89.6%, a difference of +4.6 points [+1.8, +7.8]. Exact McNemar test: p = 0.001, from 11 requests only the candidate routed correctly and none only the baseline did.
- **Legal sensitivity:** 47.6% to 100%, a change of +52.4 points [+33.3, +71.4].
- **Billing false-positive rate:** 9.1% to 1.4% [−11.9, −3.5]: the legal requests stopped landing in billing.
- **Other classes:** no change (differences of 0).
- **Macro F1:** 0.786 to 0.879; **weighted F1:** 0.857 to 0.906.

Reading the per-class rows: the report prints eight paired intervals (four classes, two measures), with no adjustment for multiplicity. An interval can be read as a planned test only for a class and measure chosen before the run and written down, for example in the evaluation's decision record. The report does not record that choice. Any other row that stands out is exploratory.

## A router that can hand off, meeting out-of-scope requests: reject option and open set

The candidate router now also meets 40 requests that belong to no agent (reference `out-of-scope`), and may hand any request to a human (prediction `human`). The two are declared separately ([DR-0033](../../docs/decisions/DR-0033-reject-option-and-open-set.md)). Handing off is the classifier abstaining; out of scope is a property of the request, and the right answer to it is `out-of-scope`.

```
uv run evalid classification report --run examples/classification/router-open-set.json --task multiclass --classes billing,technical,sales,legal --reject-label human --unknown-label out-of-scope --output reports/router-open-set.md
```

- **Reject option:** coverage 91.1% [87.1%, 94.1%], meaning it answered 255 of 280 requests. Selective accuracy 84.3% [79.3%, 88.6%] on those. Overall accuracy, 76.8%, is the product of the two. Reporting selective accuracy alone would reward handing off more often.
- **Open set:** it caught 26 of 40 out-of-scope requests (sensitivity 65.0% [48.3%, 79.4%]), and turned away 8 of 240 in-scope ones (specificity 96.7%). 9 out-of-scope requests were routed to billing. Known-class accuracy is 78.8% (189 of 240) on in-scope requests.
