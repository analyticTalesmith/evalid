"""What a published copy may hold.

`git archive` leaves out every path marked `export-ignore` in `.gitattributes`. These tests keep
the rest whole: no link may point to a file that is missing or left out.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
INTERNAL = {
    "docs/autonomy/tiers.md",
    "docs/discovery/interview.md",
    "docs/discovery/project-dossier.md",
    "docs/product/brand-notes.md",
    "docs/runbooks/going-public.md",
    "docs/runbooks/private-names.txt",
    "evidence/cost-log.md",
    "evidence/time-log.md",
}
SKIPPED_FOLDERS = {"node_modules", "dist", "reports", "mutants", "out"}
TEXT_SUFFIXES = (
    *(".md", ".txt", ".py", ".toml", ".yml", ".yaml", ".json", ".jsonl", ".csv", ".svg"),
    *(".mmd", ".mjs", ".ts", ".tsx", ".html", ".css", ".lock"),
)
# [text](path), [text](path "title") and [label]: path
LINK = re.compile(
    r"\[[^\]]*\]\(<?([^)\s>]+)>?(?:\s+[\"'][^)]*)?\)|^\[[^\]]+\]:\s+(\S+)", re.MULTILINE
)
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.DOTALL)


def _public_files(*suffixes: str) -> list[Path]:
    files: list[Path] = []
    for path in ROOT.rglob("*"):
        parts = path.relative_to(ROOT).parts
        hidden = any(
            (part.startswith(".") and part != ".github") or part in SKIPPED_FOLDERS
            for part in parts
        )
        if path.suffix in suffixes and not hidden and "/".join(parts) not in INTERNAL:
            files.append(path)
    return files


def _public_pages() -> list[Path]:
    return _public_files(".md")


def _targets(text: str) -> list[str]:
    return [inline or reference for inline, reference in LINK.findall(CODE.sub("", text))]


def test_every_internal_file_is_left_out_of_a_published_copy() -> None:
    lines = (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
    marked = {line.split()[0] for line in lines if line.endswith(" export-ignore")}
    assert marked == INTERNAL
    # A renamed file would lose its mark. The private repository holds all of them, a
    # published copy none.
    present = {name for name in INTERNAL if (ROOT / name).exists()}
    assert present in (INTERNAL, set())


def test_no_public_page_names_an_internal_file() -> None:
    named = [
        f"{page.relative_to(ROOT).as_posix()} names {name}"
        for page in _public_pages()
        for name in INTERNAL
        if name in page.read_text(encoding="utf-8")
    ]
    assert not named, "\n".join(named)


def test_no_public_file_holds_a_private_name() -> None:
    names = ROOT / "docs" / "runbooks" / "private-names.txt"
    if not names.exists():
        pytest.skip("A published copy doesn't hold the list of private names.")
    lines = names.read_text(encoding="utf-8").splitlines()
    private = re.compile("|".join(line for line in lines if line and line[0] != "#"), re.IGNORECASE)
    files = _public_files(*TEXT_SUFFIXES)
    found = [
        f"{path.relative_to(ROOT).as_posix()}: {match.group(0)}"
        for path in files
        for match in private.finditer(path.read_text(encoding="utf-8", errors="replace"))
    ]
    assert len(files) > 500
    assert not found, "\n".join(found)


def test_link_forms_are_all_read() -> None:
    text = '[a](x.md) [b](y.md "Title") `[no](code.md)`\n[c]: z.md\n'
    assert _targets(text) == ["x.md", "y.md", "z.md"]


def test_every_link_in_a_public_page_works_in_the_published_copy() -> None:
    pages = _public_pages()
    broken: list[str] = []
    for page in pages:
        for target in _targets(page.read_text(encoding="utf-8")):
            path = target.split("#")[0]
            # "&#58;" is an escaped colon in a saved report of hostile input.
            if not path or re.match(r"[a-z]+(:|&)", path):
                continue
            linked = (page.parent / path).resolve()
            name = linked.relative_to(ROOT).as_posix() if linked.is_relative_to(ROOT) else None
            if name is None or name in INTERNAL or not linked.exists():
                broken.append(f"{page.relative_to(ROOT).as_posix()} -> {target}")
    assert len(pages) > 100
    assert not broken, "\n".join(broken)
