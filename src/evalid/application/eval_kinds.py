"""Check that each case declares a known evaluation kind with what it needs (US-19)."""

from pathlib import Path

from evalid.domain.eval_kinds import KindCheckResult, check_declarations
from evalid.domain.ports import KindDeclarationReader


class KindCheckService:
    def __init__(self, reader: KindDeclarationReader) -> None:
        self._reader = reader

    def check(self, source: Path) -> KindCheckResult:
        return check_declarations(self._reader.read(source))
