# DR 0038: Trust boundaries for a local release

- **Status:** accepted
- **Date:** 2026-12-15
- **Applies to:** the hardening slice of the [local release audit](../quality/2026-12-15-local-release-audit.md) (M1, M2, M7, S4, S5, S9). Amends the gate contract of DR-0007 and the labelling tool of DR-0017.

## Context

The platform reads files that other people may write: a consumer's `eval-gate.toml` and results from a cloned repository or a pull request, Promptfoo exports, CSV files, and a labelling cases file. Its reports are Markdown that users may publish. The audit reproduced two ways those inputs could reach beyond their purpose:
- a gate config wrote a `.bat` file outside its folder, and another at an absolute path;
- a crafted `case_id` put a heading, a tracking image and a `javascript:` link into the comparison report.

## Decision

The rule: **text and paths from input files are data**. They can't choose where the platform writes, and they can't add structure to a report.

- **Gate configs are confined to their repository.** `baseline`, `candidate`, `report` and `summary` must resolve, symlinks included, inside the repository that holds `eval-gate.toml`: the nearest enclosing folder with a `.git` entry, or else the config's own folder. A pull request can already change anything inside its repository, but nothing outside it. The meal-planner example's `gates/*.toml` files read `../evals` within the example, which this allows.
  - A path must be relative: a drive, a root or a network share (`//host/share`) is refused before any file-system call, because on Windows resolving a UNC path contacts that host.
  - Nothing may point into the `.git` folder.
  - `report` must end in `.md` and `summary` in `.json`.
  - An existing output that is a symlink or not a regular file is refused.
  - Outputs are staged under a fresh, exclusively created random name and then moved into place, so a file or link committed at a predictable staging name can't redirect the write.
  - The consumer `name` is escaped wherever it is written: the report, the brief and the GitHub step summary.
- **Every string from an input file is escaped in reports.** Every report writer passes case IDs, tags, run labels, class, group and factor names through `escape_cell`, or shows them as code through `code_span`.
  - `escape_cell` also escapes `&` and `>`, and breaks bare autolinks (`://`, `www.` and email addresses) with an entity, so a value from a file can't become a clickable link. Rendered, the text reads the same. The validity report still links artifact URLs on purpose (DR-0023).
  - `code_span` shows a label exactly inside backticks, where Markdown decodes no escapes and makes no links. It chooses a longer fence when the label holds backticks.
  - A Promptfoo `metadata.case_id` must be one line of at most 128 characters, like other labels.
  - A hostile-input test covers the comparison, gate, classification (report and compare), categorical, means and ANOVA reports. The other writers were checked by reading; extending the test to them is ticketed.
- **A report never overwrites one of its inputs.** `--output` is refused when it is the same file as any input path, including `--promptfoo`'s `[LEVEL=]PATH` text and hard links (compared with `os.path.samefile`), or when it is a symlink. The user types `--output` themselves, so any extension is allowed.
- **Private content stays in ignored places.**
  - Both Promptfoo runners pass `eval --no-write`, so results don't go into Promptfoo's database.
  - Both runners point `PROMPTFOO_CONFIG_DIR` at the ignored `.eval-platform/promptfoo/`, so Promptfoo's logs stay there, not in the user's home folder.
  - `reports/`, `.hypothesis/` and `sbom-*.json` are gitignored.
- **Child processes get an allowlisted environment.** Promptfoo, and the `uv run python` provider it starts, receive only what they need to run:
  - system and temporary paths;
  - the user profile folders;
  - locale, and `PYTHONUTF8` and `PYTHONIOENCODING`;
  - `UV_*` settings;
  - the `PROMPTFOO_*` values the runner sets itself, including `PROMPTFOO_DISABLE_SHARING=1`.

  API keys, `OTEL_*` settings and other `PROMPTFOO_*` overrides from the caller's shell are not passed on. The Python runner and `scripts/run-eval.mjs` share one list, and a test keeps them equal.
- **The labelling tool:**
  - `case_id` and `case_type` from the cases file follow the same formula rule as rater names (no leading `=`, `+`, `-` or `@`), because they are written into the ratings CSV;
  - request bodies over 1 MiB are refused with status 413;
  - the trust model is documented: one local user, no login, and the adjudication view shows every rater's labels by design.

## Reason

- **Least authority:** a configuration describes an evaluation; it has no reason to reach outside its repository or to name an executable file type.
- **Escape at output:** values are escaped when written, not when read, so every report gets the same protection and stored data stays exact.
- **No leaks by inheritance:** an allowlisted environment protects secrets the user never meant to share with Promptfoo, rather than relying on Promptfoo not to log them.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Confine gate paths to the repository, escape at output, allowlist the child environment (chosen)** | Closes the reproduced paths with small, testable rules | Consumers can't point a gate at results outside their repository |
| Confine gate paths to the config's own folder | Simplest rule | Breaks configs kept in a subfolder, such as the meal-planner example's `gates/` |
| Validate and reject hostile labels at read time | Reports need no escaping | Rejects legitimate labels with `*` or `_`; every new report still needs care |
| Sanitise HTML in reports | Handles more renderers | A Markdown sanitiser is a dependency, and escaping already removes the structure |
| Pass the full environment, deny a list of known secret names | No breakage from a missing variable | Fails open for any secret not on the list |
| Confine only the gate outputs, not its inputs | Results could live elsewhere | Reading files outside the repository isn't needed by any consumer, and a single rule is simpler |

## Consequences

- A gate config whose paths resolve outside its repository now stops with exit 2 and says why. All shipped consumer configs stay inside.
- Outside a repository (a copied folder), the config's own folder is the boundary.
- Promptfoo's web viewer no longer shows runs from `eval-platform run`, because `--no-write` keeps them out of its database.
- If a future model provider needs a variable that isn't allowlisted, it has to be added to the allowlist explicitly.
- Limits that remain:
  - there's no file-size limit on inputs (ticketed with the performance work);
  - pattern escaping can't make arbitrary Markdown renderers safe;
  - the labelling tool trusts every local process, as before;
  - the boundary is the nearest folder with a `.git` entry, so a consumer folder with no repository of its own, extracted inside one (for example a home folder kept as a dotfiles repository), gets that wider repository as its boundary. Accepted for a local release;
  - in the reusable workflow, the platform's own checkout sits inside the consumer's workspace, so a gate could write `.md` or `.json` files there; nothing loads them (ticketed);
  - console output can still carry terminal escape codes from CSV labels, which the CSV readers don't refuse (ticketed).

## Revisit when

The platform runs as a shared service, accepts uploads, or publishes reports itself.
