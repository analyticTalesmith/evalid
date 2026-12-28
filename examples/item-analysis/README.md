# Item analysis example (rung 5c, DR-0022)

`item-scores.csv` is synthetic, made by `generate.py` with seed 20261222.
- **Setup:** a judge scored 80 support answers on a 7-item rubric, and the items are summed into one quality score.
- **The items:**
  - six are scored 1–5;
  - five of them track the answer's underlying quality, with weights in the generator of accuracy 0.9, completeness 0.8, actionable 0.8, clarity 0.7 and tone 0.4 (raw weights on the scale, not standardised loadings);
  - the sixth, `length`, has weight 0 and does not track quality at all;
  - `safe` is 0 or 1, and fails about 2 answers in 100, independently of quality.

```powershell
uv run evalid item-analysis --scores examples/item-analysis/item-scores.csv
```

**Cronbach's α = 0.767**, 95% interval [0.679, 0.837].

| Item | Mean | Correlation with the rest (95%) | α if deleted | Flags |
|---|---:|---|---:|---|
| accuracy | 3.062 | 0.712 [0.584, 0.806] | 0.680 | — |
| completeness | 3.038 | 0.650 [0.502, 0.761] | 0.698 | — |
| actionable | 3.087 | 0.671 [0.529, 0.776] | 0.692 | — |
| clarity | 3.013 | 0.499 [0.314, 0.648] | 0.735 | — |
| tone | 2.975 | 0.633 [0.480, 0.749] | 0.708 | — |
| length | 2.913 | 0.052 [−0.170, 0.268] | 0.806 | weak, raises alpha |
| safe | 0.950 | 0.045 [−0.177, 0.262] | 0.789 | weak, raises alpha, near ceiling |

Reading it:
- **`length` is the one item to rethink.** It barely correlates with the rest; its interval includes 0, and α rises from 0.767 to 0.806 without it. Answer length is not part of quality here, so it should be scored separately or dropped.
- **`safe` is flagged, but the flags do not mean "delete it".** A safety check that almost every answer passes cannot correlate with quality, and that is expected. Here content decides: keep it, but as a separate gate (any failure blocks) rather than one point in a sum, where four failures out of 80 barely move the total.
- **Without both, α is 0.840 [0.776, 0.889]** (`--exclude-item length --exclude-item safe`). Removing items because α rises capitalises on chance in this sample, so make that decision on content, as above, and confirm it on new data.
- **The order of the five good items is noisy.** Clarity (weight 0.7) correlates less with the rest than tone (weight 0.4): 0.499 against 0.633. Rounding to whole scores and a sample of 80 move these numbers enough to swap them, and their intervals overlap.
