# Rater agreement

**Ratings:** meal-plan-reviews

- Scale: nominal (declared, applies to every dimension).
- 3 blank ratings (not rated) were not analysed.
- Adjudication protocol: A third reviewer settles each disagreement; original ratings are kept.

## Dimension: allergen

Raters: reviewer-a, reviewer-b. 150 cases rated by two or more raters (300 ratings); 0 cases rated by one rater only, excluded.

| Measure | Value | Interval | Method |
|---|---:|---|---|
| Raw agreement | 91.3% | [85.7%, 94.9%] | Wilson 95% interval over cases |
| Cohen's kappa | 0.765 | [0.644, 0.886] | 95% large-sample interval (Fleiss, Cohen & Everitt 1969 standard error), clipped to [-1, 1] |
| Krippendorff's alpha (nominal) | 0.765 | [0.633, 0.873] | case-bootstrap 95% percentile interval (2000 resamples, seed 0) |

### Ratings by rater (cases rated by two or more raters)

| Rater | fail | pass |
|---|---:|---:|
| reviewer-a | 34 | 116 |
| reviewer-b | 39 | 111 |

### Disagreement by case type

| Case type | Cases | Cases with disagreement | Raw agreement |
|---|---:|---:|---:|
| multi-day | 50 | 5 | 90.0% |
| single-day | 100 | 8 | 92.0% |

### Cases to adjudicate (13)

plan-010, plan-020, plan-026, plan-029, plan-049, plan-068, plan-076, plan-078, plan-083, plan-103, plan-122, plan-137, plan-139

## Dimension: tone

Raters: reviewer-a, reviewer-b. 147 cases rated by two or more raters (294 ratings); 3 cases rated by one rater only, excluded.

| Measure | Value | Interval | Method |
|---|---:|---|---|
| Raw agreement | 70.7% | [62.9%, 77.5%] | Wilson 95% interval over cases |
| Cohen's kappa | 0.413 | [0.266, 0.561] | 95% large-sample interval (Fleiss, Cohen & Everitt 1969 standard error), clipped to [-1, 1] |
| Krippendorff's alpha (nominal) | 0.415 | [0.267, 0.564] | case-bootstrap 95% percentile interval (2000 resamples, seed 0) |

### Ratings by rater (cases rated by two or more raters)

| Rater | flat | warm |
|---|---:|---:|
| reviewer-a | 68 | 79 |
| reviewer-b | 71 | 76 |

### Disagreement by case type

| Case type | Cases | Cases with disagreement | Raw agreement |
|---|---:|---:|---:|
| multi-day | 49 | 16 | 67.3% |
| single-day | 98 | 27 | 72.4% |

### Cases to adjudicate (43)

plan-001, plan-002, plan-003, plan-006, plan-007, plan-011, plan-013, plan-016, plan-021, plan-023, plan-025, plan-026, plan-028, plan-029, plan-033, plan-035, plan-036, plan-038, plan-040, plan-041, plan-042, plan-050, plan-055, plan-062, plan-070, plan-079, plan-081, plan-083, plan-085, plan-094, plan-095, plan-098, plan-106, plan-118, plan-122, plan-124, plan-125, plan-126, plan-136, plan-138, plan-143, plan-149, plan-150

## Interpretation limits

- Agreement is reliability, not validity: raters can agree and both be wrong. Accuracy needs a reference standard (judge calibration, US-25).
- The analysis assumes each rater rated independently, without seeing the others' ratings. The file cannot show whether they did.
- Raw agreement is the share of pairable ratings matched by another rating of the same case (Krippendorff's observed agreement). With two ratings per case it is the share of cases where the raters agree.
- Cohen's kappa depends on how common each category is. When one category dominates, kappa can be low despite high raw agreement; read the rating counts.
- The kappa interval is a large-sample approximation. In simulation it covered about 94% at 120 cases with 40% positives, about 92% at 30 cases, and about 87% at 30 cases with 10% positives; warnings above flag small or skewed dimensions.
- Krippendorff's alpha and multi-rater raw agreement intervals resample cases (2000 resamples, seed 0); with few cases they are rough.
- Case-type rows are descriptive, with no chance correction or interval.
- Each dimension is analysed on its own; dimensions are never pooled.
