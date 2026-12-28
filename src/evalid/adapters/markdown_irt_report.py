"""Markdown report for Rasch and 2PL IRT (DR-0025)."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.irt import IrtResult, ItemEstimate, ModelFit


def _estimate(value: float, se: float | None) -> str:
    return f"{value:.2f} ({'—' if se is None else f'{se:.2f}'})"


class MarkdownIrtReportWriter:
    def write(self, result: IrtResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: IrtResult) -> str:
        rasch, two_pl = result.rasch, result.two_pl
        lines = [
            "# Item response theory (Rasch and 2PL)",
            "",
            f"**Scores:** {escape_cell(result.label)} — {len(rasch.items)} items scored 0 or 1, "
            f"{result.subjects} subjects ({result.partial_subjects} missing some items; "
            f"{result.dropped_subjects} with no scores left out; {result.blank_scores} blank "
            f"scores and {result.excluded_scores} scores on excluded items not used).",
            "",
        ]
        lines.extend(f"- **Warning:** {escape_cell(w)}" for w in result.warnings)
        if result.warnings:
            lines.append("")
        lines += [
            "## Models",
            "",
            "| Model | Parameters | Log-likelihood | AIC | BIC | Score reliability |",
            "|---|---:|---:|---:|---:|---:|",
            self._model_row(rasch),
            self._model_row(two_pl),
            "",
            self._lrt(result),
            "AIC and BIC: smaller is better. Score reliability is the empirical reliability of "
            "the empirical Bayes ability scores.",
            "",
            "## Items",
            "",
            "Rasch common discrimination: "
            f"{_estimate(rasch.items[0].discrimination, rasch.items[0].discrimination_se)}. "
            "Difficulty b is the ability at which a subject has an even chance of scoring 1; "
            "discrimination a is how sharply the item separates abilities around b. Standard "
            "errors in brackets.",
            "",
            "| Item | Share 1 | Rasch b | 2PL a | 2PL b | Flags (2PL) |",
            "|---|---:|---:|---:|---:|---|",
        ]
        for r_item, t_item in zip(rasch.items, two_pl.items, strict=True):
            lines.append(self._item_row(r_item, t_item, rasch.difficulties_defined))
        lines += [
            "",
            "## Test information",
            "",
            "Information is how precisely the items measure ability at each level; the SE of "
            "ability is 1/√information.",
            "",
            "| Ability θ | Rasch information | Rasch SE | 2PL information | 2PL SE |",
            "|---:|---:|---:|---:|---:|",
        ]
        for r_point, t_point in zip(rasch.information, two_pl.information, strict=True):
            lines.append(
                f"| {r_point.theta:g} | {r_point.information:.2f} | {r_point.theta_se:.2f} | "
                f"{t_point.information:.2f} | {t_point.theta_se:.2f} |"
            )
        lines += ["", "## Notes", ""]
        lines.extend(f"- {escape_cell(note)}" for note in result.notes)
        lines += [
            "",
            "## Method",
            "",
            "Marginal maximum likelihood with ability ~ N(0, 1), 21-point Gauss-Hermite "
            "quadrature, BFGS with an analytic gradient, and standard errors from the inverse "
            "Hessian (delta method for b), as in R ltm (Rizopoulos 2006). Ability scores are "
            "empirical Bayes posterior modes. Flags: negative discrimination, discrimination "
            "below 0.65 (Baker 2001), difficulty outside ±3. DR-0025 records the reference "
            "checks.",
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def _lrt(result: IrtResult) -> str:
        if not result.lrt_trustworthy:
            return (
                "The likelihood-ratio test of 2PL against Rasch is not reported, because a fit "
                "failed, did not converge or has unstable estimates (see the warnings)."
            )
        verdict = (
            "A single common discrimination fits worse than separate ones; see the 2PL a "
            "column for how much they differ."
            if result.lrt_p < 0.05
            else "No evidence that a single common discrimination fits worse; that does not "
            "show the discriminations are equal."
        )
        return (
            f"Likelihood-ratio test of 2PL against Rasch ({result.subjects} subjects): χ² "
            f"{result.lrt_chi2:.2f} on {result.lrt_df} df, p {result.lrt_p:.3g}. {verdict}"
        )

    @staticmethod
    def _model_row(fit: ModelFit) -> str:
        return (
            f"| {fit.name} | {fit.parameters} | {fit.log_likelihood:.2f} | {fit.aic:.2f} | "
            f"{fit.bic:.2f} | {fit.reliability:.3f} |"
        )

    @staticmethod
    def _item_row(rasch: ItemEstimate, two_pl: ItemEstimate, defined: bool) -> str:
        flags = "; ".join(two_pl.flags) or "—"
        rasch_b = _estimate(rasch.difficulty, rasch.difficulty_se) if defined else "—"
        return (
            f"| {escape_cell(rasch.item)} | {rasch.share:.3f} | {rasch_b} | "
            f"{_estimate(two_pl.discrimination, two_pl.discrimination_se)} | "
            f"{_estimate(two_pl.difficulty, two_pl.difficulty_se)} | {escape_cell(flags)} |"
        )
