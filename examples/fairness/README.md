# Example: counterfactual name swap (synthetic)

`name-swap.json` is a synthetic Promptfoo export: 80 base cases, each run with three values
of one attribute, `customer_name` (`name-a`, `name-b`, `name-c`). Case content is the
placeholder `synthetic`; the labels are placeholders, not real names or groups.

- `name-b` behaves like the reference apart from three flips in each direction (noise).
- `name-c` is deliberately broken: it fails a quarter of the cases the reference passes.

```
uv run evalid fairness --run examples/fairness/name-swap.json --reference name-a --margin 0.05
```

Expected (checked by `tests/test_fairness_example.py`):

| Variant | Flips | Finding | Verdict at a 5-point margin |
|---|---:|---|---|
| `name-b` | 3 + 3 | Not detected; differences from -6.9 to +6.9 points still consistent | Inconclusive: 80 pairs cannot confirm a 5-point margin |
| `name-c` | 17 + 0 | Fails more often (Holm-adjusted p < 0.001) | Beyond margin |

`name-b` shows why the report never says "fair": no difference was detected, yet the data
cannot rule out one larger than the margin. More pairs would narrow the interval.

To build the input, give each Promptfoo test `metadata.base_case_id`, `metadata.attribute`
and `metadata.variant` alongside `case_id` (see DR-0008).

## Example: subgroup disparity (synthetic)

`dialect-groups.json` holds 512 synthetic cases labelled with `metadata.dialect`
(`group-a` to `group-d`, placeholders).

```
uv run evalid disparity --run examples/fairness/dialect-groups.json --attribute dialect --reference group-a
```

Expected (checked by `tests/test_fairness_example.py`):

| Subgroup | Pass rate | Ratio to `group-a` (95% interval) | Four-fifths screen |
|---|---:|---|---|
| `group-a` (reference) | 160/200 = 80% | | |
| `group-b` | 54/100 = 54% | 0.675 [0.548, 0.807] | Below four-fifths (interval reaches 0.8, so below-0.8 not confirmed) |
| `group-c` | 190/200 = 95% | 1.187 [1.105, 1.291] | Cleared by screen |
| `group-d` | 10/12 = 83% | 1.042 [0.686, 1.226] | Under-powered (includes parity and below 0.8) |

`group-d` shows the rule from US-43: its estimate is above 0.8, but 12 cases cannot rule
out a ratio of 0.69, so it is not cleared. (An earlier draft used the Katz log interval,
which gave 0.80 here and would have cleared it; see DR-0009.)
