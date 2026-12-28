# Classification exports

Classification analysis is opt-in and separate from the generic pass/fail comparison. The task is declared, never inferred from the data ([DR-0032](../../docs/decisions/DR-0032-classification-task-taxonomy.md); terms in [the terminology](../../docs/terminology.md)):

- **Binary classification:** exactly two classes, one declared positive (`--task binary --classes A,B --positive A`). "A or not A" and "A or B" are the same task.
- **Multiclass classification:** three or more classes, exactly one per case (`--task multiclass --classes A,B,C`), for example a router that sends each request to one of four agents.

## Promptfoo fields

Add these fields to each test:

```yaml
metadata:
  case_id: claim-001
  actual_label: supported
```

The Promptfoo result must contain a string at `response.output`. Reference labels are trimmed, case-sensitive, single-line strings of at most 128 characters, and every one must be a declared class. A prediction is trimmed and matched exactly against the declared classes; any other output is an invalid prediction: counted as incorrect, in a column of its own. The export needs a stable, unique `metadata.case_id` for each test.

For example, the relevant portion of an exported result is:

```json
{
  "success": true,
  "failureReason": 0,
  "testCase": {
    "metadata": {
      "case_id": "claim-001",
      "actual_label": "supported"
    }
  },
  "response": { "output": "supported" }
}
```

## One run

```console
uv run evalid classification report --run evals/fixtures/classification-multiclass-baseline.json --task multiclass --classes bird,cat,dog --output evals/runs/classification-report.md
```

The report gives the confusion matrix; accuracy with an exact interval against the no-information rate (always predicting the most common class); Cohen's kappa with an interval; the Matthews correlation coefficient; for each class (or the positive class of a binary task) prevalence, detection prevalence, sensitivity, specificity, PPV and NPV with exact intervals, TP, FP, TN, FN, F1, balanced accuracy, d′ and c; and, for a multiclass task, macro and weighted averages.

## Compare two runs

```console
uv run evalid classification compare --baseline evals/fixtures/classification-binary-baseline.json --candidate evals/fixtures/classification-binary-candidate.json --task binary --classes positive,negative --positive positive --output evals/runs/classification-binary.md
uv run evalid classification compare --baseline evals/fixtures/classification-multiclass-baseline.json --candidate evals/fixtures/classification-multiclass-candidate.json --task multiclass --classes bird,cat,dog --output evals/runs/classification-multiclass.md
```

Both examples are synthetic. Full Promptfoo exports stay local in the ignored `evals/runs/` directory. The report contains aggregate counts and class names, not prompts or free-form output.

The accuracy difference gets an exact McNemar test and a Newcombe paired interval. For each class, the report treats that class as positive and every other class as negative, and candidate-minus-baseline sensitivity and false-positive rates receive paired-bootstrap intervals within their class strata when each stratum contains at least two cases.

For d′ and c, the calculation adds 0.5 to each one-vs-rest confusion cell before converting hit and false-positive rates to z scores. Displayed counts and rates remain uncorrected. These signal-detection measures assume equal-variance normal distributions. With a class treated as positive, negative c indicates a more liberal tendency to predict that class; positive c a more conservative one under the model. Multiclass d′ and c are per class; they do not form one overall estimate. Small or unrepresentative samples can make all of these estimates unstable.
