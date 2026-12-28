# Validity evidence record example (US-23, DR-0023)

`record.toml` is a synthetic record for a support-answer helpfulness judge: a 7-item rubric summed into one score, used to block prompt changes that lower mean helpfulness. Its artifacts are the platform's other synthetic examples, standing in for real reports, plus a synthetic rubric review in `reviews/`.

```powershell
uv run evalid validity --record examples/validity/record.toml
```

| Source | State | Collected | Planned | Missing |
|---|---|---:|---:|---:|
| Content | evidence collected | 1 | 0 | 1 |
| Response processes | evidence collected | 1 | 1 | 0 |
| Internal structure | evidence collected | 2 | 0 | 0 |
| Relations to other variables | evidence collected | 1 | 0 | 1 |
| Consequences | planned | 0 | 1 | 0 |

Reading it:
- **"Evidence collected" is not "done", and not "supported".** The platform does not read the evidence: collected evidence can count against the interpretation. Content has a rubric review and also a named gap: nothing checks the refund policy. Relations to other variables has a judge calibrated against humans, but no comparison with customers' own ratings.
- **Consequences are only planned.** The use is to block prompt changes. Whether those blocks are right, and whether teams work around the gate, has not been looked at yet. For a gating use that is often the most important evidence.
- **One plan was overdue when this was written** (2026-12-14; more will be once their due dates pass). The report warns that the position probe was due again on 2026-11-30, after the judge prompt changed.
- **No verdict.** The report shows what supports the interpretation for this use and population, and what does not yet. It does not call the judge valid, and it warns if the record does.

Artifact links in the report are rewritten relative to the report when both are inside the working directory; otherwise they are left as written in the record, so that no local folder names reach the report.

Try it: add `summary = "The judge is validated"` to an entry, or delete the consequences entry, and run the command again to see the warnings.
