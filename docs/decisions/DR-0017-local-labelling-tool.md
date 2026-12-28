# DR-0017: Local labelling and double-review tool (FastAPI + React)

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** rung 3 labelling; `eval-platform label`; new dependencies

## Decision

`eval-platform label` starts a small local web tool for collecting the human labels that rater agreement (DR-0014), judge calibration (DR-0015) and the corrected pass rate (DR-0016) consume. The maintainer approved FastAPI and React as new dependencies on 2026-12-14.

**Inputs and output**
- `--cases FILE`: a UTF-8 CSV with `case_id` and `content`, plus an optional `case_type`. Content may span lines; it is shown as plain text, never as HTML.
- `--ratings FILE`: the DR-0014 ratings CSV, read and written in place. It is created if it does not exist.
  - Values in rows the session does not touch are kept, including other dimensions, notes and blank ratings. Formatting is normalised on every rewrite: columns in the DR-0014 order, UTF-8 without a byte-order mark, LF line ends, no blank lines, and spaces around fields trimmed.
  - The file the tool writes must be one `CsvRatingsReader` accepts. In particular every case keeps one `case_type` across all rows, raters and dimensions; at start the tool refuses a ratings file whose case types disagree with each other or with the cases file, since new rows would make the file unreadable for the analysis commands.
  - One tool per file. The tool remembers the file's SHA-256 after each read and write. If anything else has changed the file since (a spreadsheet, a second labelling tool, a sync client), it refuses to save and asks for a restart, so another writer's rows are never silently overwritten.
  - Every change rewrites the whole file through a temporary file and an atomic replace, so a crash never leaves half a file.
- `--labels A,B,...`: the allowed labels, shown in this order. `--dimension` names the dimension written on every row; if it is omitted, the file must have no dimension column.
- Rater, adjudicator and hidden-rater names and the dimension may not be blank, carry control characters or line breaks, or start with `=`, `+`, `-` or `@`.

**Double review, blind**
- Each rater types a name and labels every case.
- Each rater gets their own seeded order: a hash of the session seed and the rater name. This keeps reading-order effects from lining up across raters.
- While labelling, a rater sees only the case and their own earlier labels. They never see another rater's label, the reference, or any `--hidden-rater` (for example a judge whose verdicts share the file).
- A rater may change or clear their own labels.
- Raters may not use the adjudicator's name or a hidden rater's name, in any letter case.
- A name matches an existing rater ignoring letter case, so "ann" continues Ann's work. A name with no labels yet must be confirmed as a new rater, which catches typos that would split one person into two raters.
- At start, the tool refuses a ratings file with a rater that differs from the adjudicator or a hidden rater only in letter case, so a judge's verdicts cannot appear as a person's by a casing slip.
- In the interface, a label key acts only on the case on screen once it has loaded, never on a repeated or modified key press, and one save at a time.

**Adjudication**
- The adjudicator (`--adjudicator`, default `adjudicated`) sees every case that has at least two human ratings, with each rater's label and notes. Human raters are everyone except the adjudicator and the hidden raters.
- The adjudicator sets the reference label for disagreements one case at a time.
- Cases where the raters agree get the agreed label only through one explicit "adopt agreed labels" action, which never overwrites a label the adjudicator already set. Listing and writing happen under one lock, so a reference set or a label changed meanwhile is seen first.
- Hidden raters stay hidden here too, so the judge's verdict cannot pull the reference towards it.

**Local only**
- The server binds to 127.0.0.1 and accepts only `Host` values of `127.0.0.1` or `localhost` at its port, which guards against DNS rebinding.
- Every change must carry the tool's own request header. Another site's page cannot add a custom header without a CORS preflight, which the tool never grants, so it cannot post to the tool.
- There are no CORS headers, no accounts and no network calls. Case content stays on the machine.

**Packaging**
- FastAPI and uvicorn are an optional extra, `labelling`, and are also in the dev group for tests. The tool is run from a checkout (`uv sync --extra labelling`): the built interface is not committed, so a wheel does not contain it.
- The core install and the gate stay as they were.
- The React interface is built with Vite into `src/eval_platform/adapters/labelling_web/`. That folder is not committed, and the command says how to build it when it is missing.

## Reason

- A spreadsheet works, but it shows every rater's column side by side, which breaks blinding, and nothing stops a typo in a label.
- Blinding and per-rater order are what make the agreement and calibration figures mean what they claim.
- Writing the DR-0014 file means every analysis command can use the labels with no conversion step.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Keep spreadsheets (rejected) | No dependencies | No blinding, no label check, error-prone merges |
| Server-rendered HTML, standard library only (rejected) | No new dependencies | The roadmap names FastAPI + React; hand-rolled HTTP and escaping are easier to get wrong |
| Store labels in SQLite and export a CSV (rejected) | Safer concurrent writes | A second store and an export step; this tool serves one person at a time |
| FastAPI as a core dependency (rejected) | One install | A heavier install for every gate consumer that never labels |
| **Optional extra; DR-0014 CSV as the store** | Small core; labels go straight to the analysis commands | Atomic rewrites cost O(file) per label; fine at the ~150-case budget |

## Consequences

- New dev and runtime-extra dependencies: `fastapi`, `uvicorn`, and `httpx2` for the test client (Starlette 1.10 deprecates `httpx` there). New Node dependencies, kept in their own `labelling-ui/package.json` apart from the Promptfoo project:
  - `react` and `react-dom`;
  - `vite` and `@vitejs/plugin-react`;
  - `typescript`, `@types/react` and `@types/react-dom`.
- Python tests cover the behaviour: blinding, ordering, label checks, rewrites that keep other rows, adjudication, and the host and header guards. The thin React layer is checked in a browser, recorded in the rung 3d evidence. It has no unit tests of its own.
- Because the tool's file also holds the `adjudicated` reference (and possibly a judge), `agreement` gains `--exclude-rater` (repeatable). Without it, the reference would count as a rater and inflate agreement. An excluded name that has no ratings is refused, to catch typos, and the report names who was left out.
- Blinding is by what each screen shows, not by access control. Anyone at the machine can open the adjudication screen, or type another rater's name and see and change that rater's labels. Raters are told to use only their own name and to leave adjudication alone until labelling is finished. `case_type` is never shown to raters, because a case type such as "swapped" can hint at the answer.
- Spreadsheet formulas: names starting with `=`, `+`, `-` or `@` are refused. Notes that start with one are saved with a leading apostrophe, so "- missing allergen" stays usable as text. Line breaks in notes are joined into one line.
- If a spreadsheet holds the ratings file open on Windows, the atomic replace can fail. The tool then refuses the change and says why; the screen keeps the label so the rater can retry. Nothing is half-saved.

## Revisit when

- Several labellers need to work at the same time from different machines: that needs accounts, a real store and network exposure, and so a new decision.
- Cases need images, audio or rich formatting.
- The label budget grows past a few thousand rows, when whole-file rewrites become slow.
- The tool needs to be installed without a checkout (ship the built interface in the wheel).
- A reference adopted earlier can go stale when a rater later changes a label; the tool does not flag that yet (ticketed).
