"""Choose an analysis from a described design (US-18, DR-0031)."""

from collections.abc import Mapping, Sequence

from evalid.domain.guidance import Advice, AnalysisEntry, Dimension, advise


class GuidanceService:
    def __init__(self, dimensions: Sequence[Dimension], entries: Sequence[AnalysisEntry]) -> None:
        self.dimensions = tuple(dimensions)
        self._entries = tuple(entries)

    def advise(self, design: Mapping[str, str]) -> Advice:
        return advise(design, self.dimensions, self._entries)
