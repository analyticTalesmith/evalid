# What failed

Recorded the day it fails.

| Date | What failed | Cause | Status |
|---|---|---|---|
| 2026-12-13 | `eval-platform run` in a fresh worktree: "Promptfoo is not installed". | `node_modules/` is per checkout; the worktree had none. The error message was actionable. | Fixed by `npm ci`. |
| 2026-12-13 | Pyright strict had never been run; 42 errors on first run. | Type checking was listed in the stack but not part of the routine checks. | Fixed; now in the evidence checks. |
| 2026-12-13 | `eval-platform plan pass-rate` printed `±` as a replacement character. | The Windows console used a legacy code page for stdout, not UTF-8. | CLI output kept to ASCII (`+/-`); a test asserts CLI text is ASCII. Reports are written as UTF-8 files and are unaffected. |
