"""Files for blind hand review (DR-0060): the items to label, their key and the two runs."""

import csv
import io
import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from evalid.domain.labelling import LabelCase
from evalid.domain.review import VERSIONS, KeyEntry

KEY_COLUMNS = ("item_id", "case_id", "version")


class ReviewFiles:
    def write_items(
        self, cases: Path, key: Path, items: Sequence[LabelCase], entries: Sequence[KeyEntry]
    ) -> None:
        """Write both files, never over existing ones: replacing a key would unlink the
        labels already made from the outputs they describe."""
        _require_new((cases, key))
        columns = ["case_id", "content"]
        if any(item.case_type for item in items):
            columns.append("case_type")
        _write_csv(
            cases,
            columns,
            [[item.case_id, item.content, item.case_type or ""][: len(columns)] for item in items],
        )
        _write_csv(
            key,
            KEY_COLUMNS,
            [[entry.item_id, entry.case_id, entry.version] for entry in entries],
        )

    def read_key(self, source: Path) -> tuple[KeyEntry, ...]:
        with source.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle))
        if not rows or tuple(rows[0]) != KEY_COLUMNS:
            raise ValueError(f"{source.name} is not a key written by `review prepare`.")
        entries: list[KeyEntry] = []
        for line, row in enumerate(rows[1:], start=2):
            if len(row) != len(KEY_COLUMNS) or row[2] not in VERSIONS:
                raise ValueError(f"{source.name} line {line} is not a key entry.")
            entries.append(KeyEntry(*row))
        if not entries:
            raise ValueError(f"{source.name} has no entries.")
        return tuple(entries)

    def write_runs(self, runs: Mapping[Path, Mapping[str, str]]) -> None:
        """One JSON line per case, in the format `compare` reads (DR-0047). Like
        `write_items`, never over an existing file, and then neither is written."""
        _require_new(runs)
        for target, outcomes in runs.items():
            lines = [
                json.dumps({"case_id": case_id, "outcome": outcome})
                for case_id, outcome in outcomes.items()
            ]
            _write(target, "".join(f"{line}\n" for line in lines))


def _require_new(paths: Iterable[Path]) -> None:
    for path in paths:
        if path.exists() or path.is_symlink():
            raise ValueError(f"{path} already exists; choose new file names.")


def _write_csv(target: Path, header: Sequence[str], rows: Sequence[Sequence[str]]) -> None:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    _write(target, buffer.getvalue())


def _write(target: Path, text: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(text.encode("utf-8"))
