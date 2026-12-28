"""Identify rubric and prompt files by size and SHA-256 without reading them into reports."""

import hashlib
from pathlib import Path

from evalid.domain.judge import Fingerprint


class Sha256Fingerprinter:
    def fingerprint(self, source: Path) -> Fingerprint:
        """CRLF is read as LF, so a Windows and a Linux checkout of one file match."""
        content = source.read_bytes().replace(b"\r\n", b"\n")
        return Fingerprint(source.name, len(content), self.of(content))

    @staticmethod
    def of(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()
