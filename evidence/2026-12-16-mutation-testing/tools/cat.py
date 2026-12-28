"""Sort surviving mutants into categories; write per-module triage queues."""

# Run from the project root after: uv run mutmut results --all true > mutmut-results.txt
# Order: classify.py, then cat.py, then resplit.py (DR-0041).
import collections
import json
import pathlib
import re

recs = json.loads(pathlib.Path("mutmut-survivors.json").read_text())
SECURITY_TEXT = (
    "markdown_text.escape_cell",
    "markdown_text.code_span",
    "gate_outputs.GitHubActionsPublisher._line",
)


def fn(r):
    parts = r["name"].split(".")
    f = parts[-1].split("__mutmut_")[0].replace("xǁ", "").replace("ǁ", ".").removeprefix("x_")
    return f"{parts[2]}.{f}"


def category(r):
    d = "\n".join(r["diff"])
    plus = [line for line in r["diff"] if line.startswith("+")]
    minus = [line for line in r["diff"] if line.startswith("-")]
    if r["status"] in ("timeout", "no tests"):
        return r["status"]
    if fn(r) in SECURITY_TEXT:
        return "logic"
    if r["kind"] == "wording":
        return "wording"
    if any(re.search(r"raise \w+\(None\)", line) for line in plus):
        return "message"
    if any("strict=" in line for line in minus) and all(
        ("strict=" not in line) or re.search(r"strict=(None|False)", line) for line in plus
    ):
        return "zip-strict"
    if re.search(r"encoding=|newline=", d) and all(
        re.sub(r"(encoding|newline)=[^,)]*,? ?", "", line[1:])
        == re.sub(r"(encoding|newline)=[^,)]*,? ?", "", m[1:])
        for line, m in zip(plus, minus, strict=False)
    ):
        return "platform-default"
    return "logic"


out = collections.defaultdict(list)
counts = collections.Counter()
for r in recs:
    c = category(r)
    r["category"] = c
    counts[c] += 1
    if c in ("logic", "timeout", "no tests", "zip-strict"):
        out[r["name"].split(".")[2]].append(
            {"name": r["name"], "function": fn(r), "status": r["status"], "diff": r["diff"]}
        )
pathlib.Path("mutmut-survivors.json").write_text(json.dumps(recs, indent=1, ensure_ascii=False))
q = pathlib.Path("mutmut-queues")
q.mkdir(exist_ok=True)
for m, items in out.items():
    (q / f"{m}.json").write_text(json.dumps(items, indent=1, ensure_ascii=False))
print(counts)
for m, items in sorted(out.items(), key=lambda kv: -len(kv[1])):
    print(len(items), m)
