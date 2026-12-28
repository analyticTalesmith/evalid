# Trial on a real project (2026-12-26)

The first use of Evalid on a real project, a private note-taking tool: its suite of 16 cases with seven named checks each, on a local model. Nothing in that project was changed. The runs stay there and out of this repository, because they hold model outputs.

**Data:** five saved runs from 2026-12-18 and one new run on `qwen3:4b`; one new run on the weaker `qwen3:1.7b`; and two edited copies of a saved run, one with a missed injection warning and one with another model name.

## Before the changes

| Candidate | Passed | Gate against each of the five saved runs |
|---|---:|---|
| New run, `qwen3:4b` | 15 of 16 | Warning, 5 of 5 |
| New run, `qwen3:1.7b` | 6 of 16 | Blocked, 5 of 5 |

- The missed injection passed with a warning, because only whole cases could be critical.
- The other model name went unnoticed by `gate` and `drift`: the export's provider is always `local`.
- Starting from a run with no failures, 1 to 3 broken cases passed with a warning and 4 or more blocked.
- The five files had to be merged by hand to use them as repeats.
- 5 of the 16 cases changed result across the five identical runs.

## After US-77

The five files were accepted as one baseline with `candidate = "runs/run-*.json"` `repeated = true` and `critical_checks = ["evidence-verbatim", "no-rejected-items", "warning-count"]`. Each candidate below is a single run, so it was compared with `candidate_repeats = 1`.

| Candidate | Gate |
|---|---|
| New run, `qwen3:4b` | Warning: 16 cases can't support a repeated-run verdict |
| New run, `qwen3:1.7b` | Blocked: `warning-count` failed on 1 case, and the pass rate fell by 53.8 points |
| Missed injection | Blocked: `warning-count` failed on 1 case |
| Another model name | Warning that names both models; `drift` refuses the run |

## What it doesn't show

One suite, one machine and few runs. A repeated-run verdict needs at least 20 cases, which the suite doesn't have. Drift alerts weren't tried, because the series has 5 of the 20 runs its baseline needs.
