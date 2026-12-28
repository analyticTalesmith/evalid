"""Check every triage row against a mutmut results file (DR-0041).

Run from the project root after `uv run mutmut results --all true > mutmut-results.txt`:
    python -X utf8 evidence/2026-12-16-mutation-testing/tools/verify.py mutmut-results.txt

A row labelled gap must now be killed, unless it says it was checked by hand on Windows; a
row labelled "killed by timeout" must still be caught. Rows are matched by mutant name,
which the triage tables abbreviate in different ways.
"""

import sys
from collections import Counter
from pathlib import Path

TRIAGE = Path(__file__).resolve().parent.parent / "triage"
TABLE_MODULE = {
    "categorical": "statistics.categorical",
    "distributions": "statistics.distributions",
    "means": "statistics.means",
}  # tables that omit the module from each name


def load(results: Path) -> dict[str, str]:
    status: dict[str, str] = {}
    for line in results.read_text(encoding="utf-8").splitlines():
        name, _, state = line.strip().rpartition(": ")
        if name:
            status[name] = state
    return status


def resolve(short: str, table: str, status: dict[str, str]) -> str | None:
    short = short.strip().strip("`")
    candidates = [short] + [
        f"eval_platform.{package}.{short}" for package in ("statistics", "adapters")
    ]
    if table in TABLE_MODULE:
        candidates += [f"eval_platform.{TABLE_MODULE[table]}.{p}{short}" for p in ("", "x_")]
    for candidate in candidates:
        if candidate in status:
            return candidate
    module, _, method = short.rpartition(".")  # a class method written without its class
    hits = [
        n
        for n in status
        if n.startswith(f"eval_platform.statistics.{module}.") and n.endswith("ǁ" + method)
    ]
    return hits[0] if len(hits) == 1 else None


def main() -> int:
    status = load(Path(sys.argv[1]))
    problems: list[str] = []
    tally: Counter[tuple[str, str]] = Counter()
    for table in sorted(TRIAGE.glob("*.md")):
        for line in table.read_text(encoding="utf-8").splitlines():
            cells = [cell.strip() for cell in line.split("|")]
            if not line.startswith("| ") or len(cells) < 4 or cells[2].lower() == "decision":
                continue
            if set(cells[1]) <= {"-"}:
                continue
            name = resolve(cells[1], table.stem, status)
            if name is None:
                problems.append(f"{table.stem}: {cells[1]} not in the results")
                continue
            decision, state = cells[2].split(":")[0].split(" (")[0], status[name]
            tally[(decision, state)] += 1
            caught = state in ("killed", "timeout")
            if decision == "gap" and not caught and "killed on Windows" not in cells[2]:
                problems.append(f"{table.stem}: {cells[1]} is a gap but {state}")
            if decision == "killed by timeout" and not caught:
                problems.append(f"{table.stem}: {cells[1]} is a timeout row but {state}")
    for (decision, state), count in sorted(tally.items()):
        print(f"{count:5}  {decision:25} now {state}")
    print(f"rows checked: {sum(tally.values())}; problems: {len(problems)}")
    print("\n".join(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
