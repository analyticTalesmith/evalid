"""Classify surviving mutmut mutants as wording-only or logic, with their one-line diffs."""

# Run from the project root after: uv run mutmut results --all true > mutmut-results.txt
# Order: classify.py, then cat.py, then resplit.py (DR-0041).
import ast
import collections
import difflib
import json
import pathlib
import re

root = pathlib.Path(".")
status = {}
for line in pathlib.Path("mutmut-results.txt").read_text().splitlines():
    if ": " in line:
        name, s = line.strip().rsplit(": ", 1)
        status[name] = s


def functions(path):
    tree = ast.parse(path.read_text())
    src = path.read_text().splitlines()
    out = {}

    def visit(node, prefix):
        for child in getattr(node, "body", []):
            if isinstance(child, ast.ClassDef):
                visit(child, "")
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out[(prefix, child.name)] = child

    visit(tree, "")
    return out, src


records = []
for path in (root / "mutants" / "src").rglob("*.py"):
    module = ".".join(path.relative_to(root / "mutants" / "src").with_suffix("").parts)
    try:
        funcs, src = functions(path)
    except SyntaxError:
        continue
    for (prefix, name), node in funcs.items():
        m = re.match(r"(.*)__mutmut_(\d+)$", name)
        if not m:
            continue
        base = m.group(1)
        key = (
            f"{module}.{prefix}{base}__mutmut_{m.group(2)}"
            if prefix
            else f"{module}.{base}__mutmut_{m.group(2)}"
        )
        if status.get(key) not in ("survived", "no tests", "timeout"):
            continue
        orig = funcs.get((prefix, f"{base}__mutmut_orig"))
        if orig is None:
            continue
        a = ast.unparse(orig).splitlines()[1:]
        b = ast.unparse(node).splitlines()[1:]
        diff = [
            line
            for line in difflib.unified_diff(a, b, lineterm="", n=0)
            if line[:1] in "+-" and not line.startswith(("+++", "---"))
        ]

        # Wording-only: every changed line differs only inside string literals.
        def strip_strings(s):
            return re.sub(r"(['\"])(?:\\.|(?!\1).)*\1", "S", s)

        minus = [strip_strings(line[1:]) for line in diff if line.startswith("-")]
        plus = [strip_strings(line[1:]) for line in diff if line.startswith("+")]
        kind = "wording" if minus == plus else "logic"
        records.append({"name": key, "status": status[key], "kind": kind, "diff": diff})

pathlib.Path("mutmut-survivors.json").write_text(json.dumps(records, indent=1, ensure_ascii=False))
c = collections.Counter((r["kind"], r["status"]) for r in records)
print(c)
mods = collections.Counter((r["name"].split(".")[2], r["kind"]) for r in records)
for k, v in sorted(mods.items()):
    print(v, k)
