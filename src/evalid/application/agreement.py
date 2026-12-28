"""Rater agreement on human or judge ratings (US-12)."""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from evalid.domain.agreement import AgreementResult, RatingSet, Scale
from evalid.domain.ports import AgreementAnalyzer, AgreementReportWriter, RatingsReader


class AgreementService:
    def __init__(
        self,
        reader: RatingsReader,
        analyzer: AgreementAnalyzer,
        report_writer: AgreementReportWriter,
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(
        self,
        source: Path,
        scale: Scale,
        *,
        confidence_level: float = 0.95,
        adjudication: str | None = None,
        seed: int = 0,
        exclude_raters: Sequence[str] = (),
    ) -> AgreementResult:
        ratings = self._reader.read(source)
        excluded = tuple(sorted(set(exclude_raters)))
        present = {rating.rater for rating in ratings.ratings}
        for name in excluded:
            if name not in present:
                raise ValueError(f"--exclude-rater {name!r} has no ratings in {source.name}.")
        kept = tuple(rating for rating in ratings.ratings if rating.rater not in excluded)
        result = self._analyzer.analyze(
            RatingSet(ratings.label, kept, ratings.blank_ratings),
            scale,
            confidence_level=confidence_level,
            adjudication=adjudication,
            seed=seed,
        )
        return replace(
            result,
            excluded_raters=excluded,
            excluded_ratings=len(ratings.ratings) - len(kept),
        )

    def write_report(self, result: AgreementResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
