# How often a nightly drift alert fires

`simulate.py` draws 20,000 series per row and applies the alert rule of [DR-0058](../../docs/decisions/DR-0058-drift-alerts.md): either chart, with limits estimated from the baseline runs. It covers normal run values and pass rates of steady and flaky suites, with nothing changed, with a lasting drop and after one bad night. The pass-rate tables compare the plain charts with the alert's rule. `output.txt` is its output.

```
uv run python evidence/2026-12-25-drift-alerts/simulate.py
```
