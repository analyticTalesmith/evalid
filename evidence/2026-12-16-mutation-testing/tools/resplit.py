"""Split 'wording' survivors into prose, report structure, identifiers and f-string expressions."""

# Run from the project root after: uv run mutmut results --all true > mutmut-results.txt
# Order: classify.py, then cat.py, then resplit.py (DR-0041).
import ast
import collections
import io
import json
import pathlib
import re
import tokenize

recs = json.loads(pathlib.Path("mutmut-survivors.json").read_text())


def toks(line):
    try:
        return [
            (t.type, t.string)
            for t in tokenize.generate_tokens(io.StringIO(line.strip() + "\n").readline)
            if t.type
            not in (
                tokenize.NEWLINE,
                tokenize.NL,
                tokenize.ENDMARKER,
                tokenize.INDENT,
                tokenize.DEDENT,
            )
        ]
    except (tokenize.TokenError, SyntaxError, IndentationError):
        return None


IDENT = re.compile(r"^[A-Za-z_][\w.\-]*$")


def kind_of(r):
    minus = [line[1:] for line in r["diff"] if line.startswith("-") and not line.startswith("-def")]
    plus = [line[1:] for line in r["diff"] if line.startswith("+") and not line.startswith("+def")]
    if len(minus) != 1 or len(plus) != 1:
        return "prose"
    a, b = toks(minus[0]), toks(plus[0])
    if a is None or b is None or len(a) != len(b):
        return "prose"
    diffs = [(x, y) for x, y in zip(a, b, strict=True) if x != y]
    for (ta, sa), (_tb, _sb) in diffs:
        name = tokenize.tok_name[ta]
        if name in ("NAME", "OP", "NUMBER"):
            return "fstring-expression"
        if name == "STRING":
            try:
                value = ast.literal_eval(sa)
            except Exception:
                return "prose"
            if isinstance(value, str) and IDENT.match(value):
                return "identifier"
            if isinstance(value, str) and value.strip() == "":
                return "structure"
        if name == "FSTRING_MIDDLE" and sa.strip() == "":
            return "structure"
    return "prose"


c = collections.Counter()
for r in recs:
    if r["category"] == "wording":
        r["category"] = "wording-" + kind_of(r)
    c[r["category"]] += 1
pathlib.Path("mutmut-survivors.json").write_text(json.dumps(recs, indent=1, ensure_ascii=False))
print(c)
by = collections.Counter(
    (r["name"].split(".")[2], r["category"])
    for r in recs
    if r["category"] in ("wording-identifier", "wording-fstring-expression")
)
for k, v in sorted(by.items()):
    print(v, k)
