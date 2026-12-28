# Analysis guidance examples (US-18, DR-0031)

`evalid advise` recommends an analysis from your question and design. Every flag is optional; when a detail that would change the answer is missing, it asks for that detail instead of assuming a default. The outputs below are produced by the commands shown (checked by `tests/test_advise_example.py`).


## Two prompt versions on the same pass/fail suite

```
uv run evalid advise --question compare --outcome pass-fail --grouping versions --groups 2 --same-cases yes --repeats none
```

```text
Recommended: Paired pass/fail comparison (exact McNemar test and a paired pass-rate interval)
Run: evalid compare --baseline BASELINE.json --candidate CANDIDATE.json [--margin 0.05]
Why: Both versions answered the same cases, so each case is its own control: only the cases where the versions disagree carry evidence about a difference. The paired analysis uses that, and is more sensitive than comparing two separate pass rates.
Stories: US-01, US-15
Assumes:
  - The cases are matched by case_id in both exports.
  - Cases are independent of each other: no two come from one conversation, user or document.
  - If you declare a margin (--margin), declare it before looking at the results.
Would change the recommendation:
  - If each case falls in one of several categories (for example resolved, escalated, refused): Categorical outcomes on the same cases (not supported yet)
  - If each case has a number (a score, latency, cost or rating): Paired comparison of means (paired t-test, Hedges' g)
  - If the groups are subgroups of the cases in one run (for example user segments or languages): Subgroup disparity (pass rates against a reference subgroup, four-fifths screen)
  - If the groups are variants of the same cases that differ only in one attribute: Counterfactual fairness (paired variants that change one attribute)
  - If three or more groups are compared: Pass/fail on the same cases in three or more versions (Cochran's Q, pairwise McNemar)
  - If each group has its own cases: Independent comparison of pass rates (chi-squared or exact test)
  - If each case was run several times (promptfoo --repeat): Paired pass/fail comparison with repeated runs (paired t interval on per-case pass rates)
  - If several cases come from one source (a user, conversation or document): Clustered cases (not supported yet)
```

## Latency of three prompt variants, each on its own tickets

```
uv run evalid advise --question compare --outcome number --groups 3 --same-cases no --repeats none
```

```text
Recommended: Comparison of three or more independent means (Welch's ANOVA, eta squared)
Run: evalid anova --data VALUES.csv --group A --group B --group C
Why: Three or more groups each have their own cases. Welch's ANOVA tests whether the group means are all equal without assuming equal spreads; it does not say which groups differ.
Stories: US-36
Assumes:
  - Each group's values are roughly normal, or numerous enough for their mean to be.
  - Cases are independent of each other: no two come from one conversation, user or document.
  - Pairs to compare afterwards are chosen before seeing the results, or adjusted for all pairs.
Would change the recommendation:
  - If each case passes or fails: Independent comparison of pass rates (chi-squared or exact test), depending on --grouping
  - If each case falls in one of several categories (for example resolved, escalated, refused): Independent comparison of categorical outcomes (chi-squared or exact test, Cramer's V)
  - If two groups are compared: Independent comparison of two means (Welch's t-test, Hedges' g)
  - If the same cases were measured in every group: Repeated-measures comparison of three or more means (RM ANOVA, Greenhouse-Geisser; Friedman)
  - If each case was run several times (promptfoo --repeat): Several runs per case for this comparison (not supported yet)
  - If several cases come from one source (a user, conversation or document): Clustered cases (not supported yet)
```

## Pairing not stated: the advisor asks

```
uv run evalid advise --question compare --outcome number --groups 2
```

```text
More information is needed before an analysis can be recommended; no default is assumed. Answer:
  --same-cases: Were the same cases measured in every group?
      --same-cases yes  if the same cases were measured in every group
      --same-cases no  if each group has its own cases
  --repeats: Does each case have one independent result?
      --repeats none  if each case has one result and the cases are independent of each other
      --repeats runs  if each case was run several times (promptfoo --repeat)
      --repeats clusters  if several cases come from one source (a user, conversation or document)
```

## One classifier's scores: which question?

```
uv run evalid advise --question classifier --prediction scores --versions 1 --repeats none
```

```text
More information is needed before an analysis can be recommended; no default is assumed. Answer:
  --focus: What do you need to know about the classifier?
      --focus errors  if you want to see which mistakes it makes: true and false positives, true and false negatives
      --focus ranking  if you want to know how well it ranks positives above negatives
      --focus threshold  if you want to choose a cut-off, given what a false negative and a false positive cost
      --focus calibration  if you want to know whether its probabilities can be taken at face value
```

## Calibration asked of scores that are not probabilities

```
uv run evalid advise --question classifier --prediction scores --focus calibration
```

```text
Not possible with this design: Calibration of scores that are not probabilities
Why: Calibration asks whether a probability matches observed frequencies, so it needs probabilities. A score only orders cases: check its ranking (--focus ranking) or choose a threshold (--focus threshold).
Instead: Use the score's ranking (`evalid roc`) or a threshold (`evalid threshold`). Turning scores into probabilities (recalibration) is ticketed.
Stories: US-07, US-41
Would change the recommendation:
  - If the classifier outputs a label: Ranking, thresholds or calibration from labels (not possible)
  - If it outputs a probability that the case is positive: Probability calibration (Brier score, log loss, calibration curve and slope), depending on --versions, --repeats
  - If you want to see which mistakes it makes: true and false positives, true and false negatives: A cut-off by error-cost profile (false negatives and false positives at each threshold), depending on --versions, --repeats
  - If you want to know how well it ranks positives above negatives: Ranking quality (ROC AUC with a DeLong interval, average precision), depending on --versions, --repeats
```

## Three prompt versions on the same cases

```
uv run evalid advise --question compare --outcome number --groups 3 --same-cases yes --repeats none
```

```text
Recommended: Repeated-measures comparison of three or more means (RM ANOVA, Greenhouse-Geisser; Friedman)
Run: evalid repeated-measures --data RESULTS.csv --factor model --outcome number --metric NAME [--reference LEVEL], or --promptfoo LEVEL=RUN.json (once per condition) --file-factor model --factor model --outcome number --metric score|latency|cost
Why: The same cases were measured under every condition, a repeated-measures design: each case is its own control. Repeated-measures ANOVA, with the Greenhouse-Geisser correction, tests whether the condition means differ; Friedman's test, beside it, makes no normality assumption. Pairwise paired t-tests, Holm-adjusted, say which differ. `evalid anova` must not be used: it assumes each group has its own cases.
Stories: US-35, US-36, US-20
Assumes:
  - Every condition ran on the same case IDs; a case missing a condition is left out and counted. Repeated runs of a case are averaged.
  - Cases are independent of each other: no two come from one conversation, user or document.
  - Choose the reference condition (--reference) before looking at the results; without one, every pair is compared and adjusted for.
Would change the recommendation:
  - If each case passes or fails: Subgroup disparity (pass rates against a reference subgroup, four-fifths screen), depending on --grouping
  - If each case falls in one of several categories (for example resolved, escalated, refused): Categorical outcomes on the same cases (not supported yet)
  - If two groups are compared: Paired comparison of means (paired t-test, Hedges' g)
  - If each group has its own cases: Comparison of three or more independent means (Welch's ANOVA, eta squared)
  - If several cases come from one source (a user, conversation or document): Clustered cases (not supported yet)
```

