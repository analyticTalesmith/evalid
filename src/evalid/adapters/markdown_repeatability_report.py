"""Markdown report for run-to-run repeatability of one configuration (US-45, DR-0048)."""

from pathlib import Path

from evalid.adapters.markdown_plain_language import plain_language_lines
from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.interpretation import PlainLanguage, percent
from evalid.domain.repeatability import (
    NominalRepeatability,
    NumericRepeatability,
    RepeatabilityResult,
)

SHOWN_UNSTABLE = 100
DOES_NOT_MEAN = (
    "This is the noise of this one configuration on these cases. Another model, prompt or "
    "setting can be more or less stable, and a stable configuration can still be wrong "
    "every time."
)


def reading(result: RepeatabilityResult) -> PlainLanguage:
    if result.nominal is not None:
        return _nominal_reading(result.nominal, result.metric == "outcome")
    numeric = result.numeric
    if numeric is None:
        raise ValueError("A repeatability result has a nominal or a numeric part.")
    metric = result.metric
    if numeric.within_ms == 0:
        return PlainLanguage(
            "described",
            f"The {metric} never differed between runs of the same case.",
            "Every case gave the same value on every run, so rerunning this configuration adds "
            "no noise to this metric on these cases.",
            DOES_NOT_MEAN,
        )
    return PlainLanguage(
        "described",
        f"Two runs of the same case are expected to differ in {metric} by less than "
        f"{numeric.coefficient:.4g} 95% of the time (the repeatability coefficient).",
        f"That assumes run-to-run differences are roughly normal with the same spread in every "
        f"case; in this data {numeric.pairs_inside} of {numeric.pairs} pairs of runs "
        f"({percent(numeric.pairs_inside / numeric.pairs)}) differ by less. The run-to-run "
        f"standard deviation is {numeric.within_sd:.4g} (interval {numeric.within_sd_lower:.4g} "
        f"to {numeric.within_sd_upper:.4g}). A change in one case smaller than the coefficient "
        "could be noise.",
        DOES_NOT_MEAN,
    )


def _nominal_reading(nominal: NominalRepeatability, outcomes: bool) -> PlainLanguage:
    agree = nominal.all_agree
    runs = nominal.runs_per_case
    unstable = len(nominal.unstable)
    if unstable == 0:
        return PlainLanguage(
            "described",
            f"Every case gave the same {'outcome' if outcomes else 'label'} in all {runs} runs.",
            f"Rerunning this configuration did not change any case's "
            f"{'outcome' if outcomes else 'label'} here. With {nominal.cases} cases, the "
            "interval for the share of cases that change between runs still reaches "
            f"{percent(1 - agree.lower)}.",
            DOES_NOT_MEAN,
        )
    what = "outcome" if outcomes else "label"
    means = (
        f"In {percent(1 - agree.estimate)} of cases (interval {percent(1 - agree.upper)} to "
        f"{percent(1 - agree.lower)}) at least one of the {runs} runs gave a different {what}, "
        f"so a single run of this configuration gives some cases their {what} by chance."
    )
    if outcomes:
        means += (
            " A case that flips between two versions run once each is not, on its own, "
            "evidence of a change; compare pass rates over repeated runs with evalid compare "
            "--repeated."
        )
    return PlainLanguage(
        "described",
        f"{percent(agree.estimate)} of cases gave the same {what} in all {runs} runs; "
        f"{unstable} of {nominal.cases} changed between runs.",
        means,
        DOES_NOT_MEAN,
    )


def _about(result: RepeatabilityResult) -> str:
    if result.nominal is not None:
        return (
            "The same configuration was run several times on the same cases. The share of "
            "cases whose runs all agree is the plainest measure; Fleiss' kappa corrects "
            "agreement for chance, treating the runs of a case as exchangeable ratings."
        )
    return (
        "The same configuration was run several times on the same cases. A one-way "
        "random-effects analysis splits the spread into run-to-run noise within cases and "
        "real differences between cases."
    )


class MarkdownRepeatabilityReportWriter:
    def write(self, result: RepeatabilityResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: RepeatabilityResult) -> str:
        metric = escape_cell(result.metric)
        left_out = "; ".join(f"{escape_cell(reason)}: {count}" for reason, count in result.left_out)
        lines = [
            f"# Run-to-run repeatability of {metric}",
            "",
            f"**Data:** {escape_cell(result.label)}. **Scale:** {result.scale}."
            + (f" **Left out:** {left_out}." if left_out else ""),
            "",
            *plain_language_lines([reading(result)], _about(result)),
        ]
        lines.extend(f"- **Warning:** {escape_cell(w)}" for w in result.warnings)
        if result.warnings:
            lines.append("")
        if result.nominal is not None:
            lines += self._nominal(result.nominal, result.setup.confidence_level)
        if result.numeric is not None:
            lines += self._numeric(result.numeric, result)
        lines += ["## Notes", ""]
        lines.extend(f"- {escape_cell(note)}" for note in result.notes)
        lines += [
            "",
            "## Method",
            "",
            "Runs are treated as exchangeable within a case (one-way design). Nominal: share "
            "of cases whose runs agree with a Wilson interval; Fleiss' (1971) kappa with a "
            "seeded case-bootstrap percentile interval. Numeric: one-way random-effects ANOVA; "
            "within-case SD √MSW with a χ² interval; ICC(1) with Shrout and Fleiss's (1979) F "
            "interval (approximate when cases have different numbers of runs, with Searle's "
            "n₀ in place of the runs per case); "
            "repeatability coefficient 1.96·√2·SD (Bland and Altman 1996). See DR-0048.",
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def _nominal(nominal: NominalRepeatability, confidence_level: float) -> list[str]:
        level = f"{confidence_level * 100:g}%"
        agree = nominal.all_agree
        kappa = (
            "undefined (every run gave one outcome)"
            if nominal.kappa is None
            else f"{nominal.kappa:.3f}"
            + (
                f", {level} interval [{nominal.kappa_lower:.3f}, {nominal.kappa_upper:.3f}]"
                if nominal.kappa_lower is not None and nominal.kappa_upper is not None
                else ", no interval"
            )
        )
        outcomes = ", ".join(f"{escape_cell(o.label)} {o.count}" for o in nominal.outcomes)
        lines = [
            "## Result",
            "",
            "| Measure | Value |",
            "|---|---|",
            f"| Cases | {nominal.cases}, each with {nominal.runs_per_case} runs |",
            f"| Runs by outcome | {outcomes} |",
            f"| Cases whose {nominal.runs_per_case} runs all agree | {agree.successes} of "
            f"{agree.trials}, {percent(agree.estimate)} ({level} interval "
            f"{percent(agree.lower)} to {percent(agree.upper)}) |",
            f"| Fleiss' kappa across runs | {kappa} |",
            f"| Kappa interval method | {escape_cell(nominal.interval_method)} |",
            "",
            "## Unstable cases",
            "",
        ]
        if not nominal.unstable:
            return [*lines, "Every case gave the same outcome in all its runs.", ""]
        lines += ["| Case | Outcomes across runs |", "|---|---|"]
        for case in nominal.unstable[:SHOWN_UNSTABLE]:
            counts = ", ".join(f"{escape_cell(c.label)} {c.count}" for c in case.counts)
            lines.append(f"| {escape_cell(case.case_id)} | {counts} |")
        hidden = len(nominal.unstable) - SHOWN_UNSTABLE
        if hidden > 0:
            lines += ["", f"{hidden} more unstable cases are in the `--json` output."]
        return [*lines, ""]

    @staticmethod
    def _numeric(numeric: NumericRepeatability, result: RepeatabilityResult) -> list[str]:
        level = f"{result.setup.confidence_level * 100:g}%"
        icc = (
            "undefined (no variance between or within cases)"
            if numeric.icc is None
            else f"{numeric.icc:.3f}"
            + (
                f", {level} interval [{numeric.icc_lower:.3f}, {numeric.icc_upper:.3f}]"
                if numeric.icc_lower is not None and numeric.icc_upper is not None
                else ", no interval"
            )
        )
        runs = (
            f"{numeric.n0:g} runs per case"
            if numeric.n0.is_integer()
            else f"{numeric.n0:.2f} runs per case on average (Searle's n₀)"
        )
        lines = [
            "## Result",
            "",
            "| Measure | Value |",
            "|---|---|",
            f"| Cases | {numeric.cases}, {numeric.values} values, {runs} |",
            f"| Within-case SD | {numeric.within_sd:.4g}, {level} interval "
            f"[{numeric.within_sd_lower:.4g}, {numeric.within_sd_upper:.4g}], "
            f"{numeric.within_df} df |",
            f"| Repeatability coefficient (2.77 × SD) | {numeric.coefficient:.4g}, {level} "
            f"interval [{numeric.coefficient_lower:.4g}, {numeric.coefficient_upper:.4g}] |",
            f"| Pairs of runs differing by less than the coefficient | {numeric.pairs_inside} "
            f"of {numeric.pairs} ({percent(numeric.pairs_inside / numeric.pairs)}; 95% "
            "expected if differences are normal with equal spread) |",
            f"| ICC(1) | {icc} |",
            f"| Mean squares | between cases {numeric.between_ms:.4g}, within "
            f"{numeric.within_ms:.4g} |",
        ]
        target = result.setup.target_se
        if target is not None and numeric.runs_needed is not None:
            lines.append(
                f"| Runs per case for a case mean's SE ≤ {target:g} | {numeric.runs_needed} "
                f"(planning on the SD's upper bound: {numeric.runs_needed_upper}) |"
            )
        return [*lines, ""]
