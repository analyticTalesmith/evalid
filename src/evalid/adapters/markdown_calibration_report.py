"""Markdown report for probability calibration and scoring rules (US-41, DR-0027)."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.calibration import CalibrationResult, ScoreEstimate


def _interval(estimate: ScoreEstimate) -> str:
    if estimate.lower is None or estimate.upper is None:
        return "—"
    return f"[{estimate.lower:.4f}, {estimate.upper:.4f}]"


def _value(estimate: ScoreEstimate) -> str:
    return "infinite" if estimate.lower is None else f"{estimate.value:.4f}"


class MarkdownCalibrationReportWriter:
    def write(self, result: CalibrationResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: CalibrationResult) -> str:
        level = f"{result.confidence_level * 100:g}%"
        positive = escape_cell(result.positive_label)
        lines = [
            "# Probability calibration and scoring",
            "",
            f"**Run:** {escape_cell(result.label)}. **Positive class:** {positive}. "
            f"**Scale:** {result.scale}.",
            f"**Cases used:** {result.cases} ({result.positives} positive). **Left out:** "
            f"{result.errors} provider errors, {result.unusable} outputs that are not numbers, "
            f"{result.out_of_scale} outside the {result.scale} scale. Nothing is converted to a "
            "label or clipped.",
            "",
        ]
        lines.extend(f"- **Warning:** {escape_cell(w)}" for w in result.warnings)
        if result.warnings:
            lines.append("")
        lines += [
            "## Scoring rules",
            "",
            f"Lower is better for both. Intervals are {level}, over {result.cases} cases.",
            "",
            f"| Score | Value | {level} interval |",
            "|---|---:|---|",
            f"| Brier score | {_value(result.brier)} | {_interval(result.brier)} |",
            f"| Log loss | {_value(result.log_loss)} | {_interval(result.log_loss)} |",
            "",
            f"Brier skill score against always predicting the observed rate "
            f"({result.observed_rate:.3f}): {result.brier_skill:+.3f} (above 0 is better than "
            "that constant forecast).",
            "",
            "## Calibration",
            "",
            "Do stated probabilities match how often the positive class actually occurs?",
            "",
            f"Mean predicted probability {result.mean_predicted:.3f} against an observed rate of "
            f"{result.observed_rate:.3f} ({result.positives} of {result.cases}).",
            "",
        ]
        cox = result.cox
        if cox is None:
            lines.append("The calibration intercept and slope are not fitted (see the warnings).")
        else:
            direction = (
                "too extreme (overconfident)"
                if cox.slope_upper < 1
                else "too timid (underconfident)"
                if cox.slope_lower > 1
                else "neither shown too extreme nor too timid"
            )
            lines += [
                f"| Measure (logistic fit over {cox.cases} cases) | Estimate | {level} interval "
                "| Ideal |",
                "|---|---:|---|---:|",
                f"| Calibration slope | {cox.slope:.3f} | [{cox.slope_lower:.3f}, "
                f"{cox.slope_upper:.3f}] | 1 |",
                f"| Calibration intercept | {cox.intercept:.3f} | [{cox.intercept_lower:.3f}, "
                f"{cox.intercept_upper:.3f}] | 0 |",
                f"| Calibration-in-the-large (slope fixed at 1) | {cox.large:.3f} | "
                f"[{cox.large_lower:.3f}, {cox.large_upper:.3f}] | 0 |",
                "",
                f"Slope: the probabilities are {direction}. A positive calibration-in-the-large "
                "means the positive class occurs more often than predicted overall; negative, "
                "less often."
                + (
                    f" {result.cox_excluded} cases with probability exactly 0 or 1 have no "
                    "logit and are left out of this fit."
                    if result.cox_excluded
                    else ""
                ),
            ]
        tested = result.cases - result.cox_excluded
        left_out = (
            f" ({result.cox_excluded} with probability exactly 0 or 1 left out)"
            if result.cox_excluded
            else ""
        )
        if result.spiegelhalter_z is not None and result.spiegelhalter_p is not None:
            alpha = 1 - result.confidence_level
            lines += [
                "",
                f"Spiegelhalter's test over {tested} cases{left_out}: z "
                f"{result.spiegelhalter_z:+.2f}, p {result.spiegelhalter_p:.3g}. "
                + (
                    f"Evidence of miscalibration at the {alpha:g} level"
                    + (
                        " (z > 0: the Brier score is larger than calibrated probabilities "
                        "would give)."
                        if result.spiegelhalter_z > 0
                        else " (z < 0: the Brier score is smaller than calibrated "
                        "probabilities would give, as when they are too timid)."
                    )
                    if result.spiegelhalter_p < alpha
                    else f"No evidence of miscalibration at the {alpha:g} level from this "
                    "test; that does not show the probabilities are right."
                ),
            ]
        else:
            lines += ["", "Spiegelhalter's test is undefined here (see the warnings)."]
        lines += [
            "",
            f"### By predicted probability ({len(result.bins)} equal-width bins)",
            "",
            f"| Predicted | Cases | Mean predicted | Observed rate | {level} interval | Outside |",
            "|---|---:|---:|---:|---|---|",
        ]
        for b in result.bins:
            span = f"{b.lower:.2f}–{b.upper:.2f}"
            if not b.count or b.observed is None or b.mean_predicted is None:
                lines.append(f"| {span} | 0 | — | — | — | — |")
                continue
            lines.append(
                f"| {span} | {b.count} | {b.mean_predicted:.3f} | {b.observed:.3f} | "
                f"[{b.observed_lower:.3f}, {b.observed_upper:.3f}] | "
                f"{'yes' if b.outside else 'no'} |"
            )
        murphy = result.murphy
        lines += [
            "",
            "Murphy decomposition of the Brier score over these bins: reliability "
            f"{murphy.reliability:.4f} (miscalibration, lower is better) − resolution "
            f"{murphy.resolution:.4f} (how much predictions sort outcomes, higher is better) + "
            f"uncertainty {murphy.uncertainty:.4f} (the base rate's own) + within-bin "
            f"{murphy.within_bin:+.4f}. Expected calibration error "
            f"{result.expected_calibration_error:.4f}; it depends on the bins and is biased "
            "upward when bins are small.",
            "",
            "## Discrimination",
            "",
            "Do positives get higher probabilities than negatives? This is about ranking, not "
            "about whether the numbers are right.",
            "",
        ]
        auc = result.auc
        interval = (
            "no interval (degenerate)"
            if auc.lower is None or auc.upper is None
            else f"{level} interval [{auc.lower:.3f}, {auc.upper:.3f}]"
        )
        lines += [
            f"ROC AUC {auc.estimate:.3f}, {interval}, from {result.positives} positives and "
            f"{result.cases - result.positives} negatives (0.5 is chance).",
            "",
            "## Notes",
            "",
        ]
        lines.extend(f"- {escape_cell(note)}" for note in result.notes)
        lines += [
            "",
            "## Method",
            "",
            "Brier score and log loss with normal intervals for the mean; equal-width bins "
            "(an edge value to the lower bin, as in scikit-learn) with Wilson intervals; lower "
            "score bounds truncated at 0; Murphy (1973) "
            "decomposition; logistic recalibration (Cox 1958) by Newton-Raphson with Wald "
            "intervals; Spiegelhalter (1986) z-test; DeLong AUC (DR-0011). This report gives "
            "evidence, not a verdict. DR-0027 records the reference checks.",
            "",
        ]
        return "\n".join(lines)
