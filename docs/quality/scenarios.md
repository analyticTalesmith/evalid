# Quality scenarios and measures

Thresholds and interpretation rules are declared before the first comparative run. These measures check the platform's methods and evidence; they do not establish that any evaluated system is valid or useful.

| Scenario | Measure / threshold | Status / limitation |
|---|---|---|
| Reference calculation | Wilson, exact McNemar, and paired bootstrap outputs agree with reference examples within documented tolerance | Implemented; independent execution is unverified |
| Paired comparison | Inputs align by case ID; discordant pairs and pair-level resampling are retained | Implemented; repeated IDs and mismatched case sets are rejected |
| Classification diagnostics | Explicit reference labels, predictions, four confusion counts per class, and per-class d′/criterion agree with worked examples | Implemented; synthetic binary and three-class paths exercised; independent reference calculation remains unverified |
| Classification pairing | Actual labels agree by case ID; errors are removed from both denominators; paired sensitivity/FAR intervals preserve case pairs | Implemented; malformed and error-row behavior not independently exercised |
| Uncertain result | Interval, sample size, effect, seed, and limitations appear in the local report | Implemented; report output has not been run |
| Unsupported claim | Report distinguishes observed results from assumptions and validity/causality claims | Implemented in report copy; user review remains needed |
| Regression gate | Rule and threshold are supplied by the consumer before the run | Planned; a statistical threshold does not choose business risk tolerance |
| No-spend execution | Bundled local run uses an `exec:` fixture; comparison runs without invoking a provider; no billing setup or usage charges | Implemented by local path; not executed in this session |
| Private data | Full Promptfoo exports are kept under ignored `evals/runs/`; report excludes prompts and raw outputs | Implemented by path and field selection; not executed in this session |
| Eval quality | Each eval's construct, item coverage, and known blind spots are reviewable | Planned; evaluating the evaluator is part of the product, not an inferred property |
| Setup friction | Record steps, interventions, and elapsed time to configure a second consumer | Planned; use the evidence to remove repeated ceremony without inventing a speed target |
