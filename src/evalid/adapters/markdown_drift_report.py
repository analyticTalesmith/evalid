"""Markdown report for drift across scheduled runs of a fixed suite (US-46, DR-0049)."""

from pathlib import Path

from evalid.adapters.markdown_plain_language import plain_language_lines
from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.drift import ChartedRun, DriftPending, DriftResult
from evalid.domain.interpretation import PlainLanguage


def _day(run: ChartedRun) -> str:
    return run.run_at.isoformat()


ARL_CAP = 1_000_000  # beyond this the Markov-chain run length is not precise enough to print


def _arl(value: float) -> str:
    return "more than 1,000,000 runs" if value > ARL_CAP else f"{value:.0f} runs"


def _trend_sentence(result: DriftResult) -> str:
    trend = result.trend
    alpha = 1 - result.setup.confidence_level
    if trend.p_value is None:
        return (
            "The trend test could not be run: the serial-correlation correction factor is "
            "not positive, so the corrected variance is undefined."
        )
    found = "detects" if trend.p_value < alpha else "does not detect"
    return (
        f"Mann-Kendall's test {found} a trend across the whole series at the {alpha:g} level "
        f"(p {trend.p_value:.3g}, Sen's slope {trend.sen_slope_per_day:+.4g} per day)."
    )


def reading(result: DriftResult) -> PlainLanguage:
    after = [run for run in result.runs if not run.baseline]
    flagged = [run for run in after if run.xmr_beyond or run.ewma_beyond]
    trend = _trend_sentence(result)
    if not flagged:
        return PlainLanguage(
            "described",
            "No run after the baseline is beyond the control limits.",
            "The runs after the baseline stayed within the run-to-run noise of the baseline "
            f"period, on both the individuals and the EWMA chart. {trend}",
            "No signal does not prove nothing changed: a shift smaller than the noise, or one "
            "in cases the suite doesn't cover, would not show here.",
        )
    first = flagged[0]
    charts = " and ".join(
        name for name, side in (("XmR", first.xmr_beyond), ("EWMA", first.ewma_beyond)) if side
    )
    noun = "charts" if " and " in charts else "chart"
    since = after[after.index(first) + 1 :]
    xmr_count = sum(1 for run in after if run.xmr_beyond)
    ewma_count = sum(1 for run in since if run.ewma_beyond)
    detail = [f"{xmr_count} run(s) after the baseline are beyond the individuals (XmR) limits."]
    if since:
        detail.append(
            f"The EWMA is beyond its limit on {ewma_count} of the {len(since)} runs since "
            "the first signal; those are one persisting signal, not separate ones."
        )
    chance = (
        "if the limits were exact, the individuals chart raises a false alarm about once in "
        f"{result.xmr_arl:.0f} runs, and the EWMA chart after about {_arl(result.ewma_arl)} on "
        "average, when nothing has changed"
    )
    return PlainLanguage(
        "described",
        f"First signal on {first.run_at.isoformat()} ({charts} {noun}).",
        "The suite's results moved further from the baseline than its run-to-run noise "
        f"usually takes them. {' '.join(detail)} Check what changed around that date (the "
        f"model version, the provider, the suite or the cases) before acting. {trend}",
        f"A signal is a reason to check, not a confirmed change: {chance}.",
    )


_ABOUT = (
    "Scheduled runs of a fixed suite are charted against a baseline period. The individuals "
    "(XmR) chart catches large sudden shifts and the EWMA chart small sustained ones; both "
    "take their limits from the baseline's run-to-run spread, not from a binomial formula, "
    "because every run uses the same cases. Mann-Kendall's test looks for a trend."
)


# From evidence/2026-12-25-drift-alerts.
_FALSE_ALARMS = (
    "Either chart can alert, so false alarms come more often than either run length below "
    "suggests. In simulation with nothing changed, up to 17% of series alerted at least once "
    "within 30 runs when alerting on one side, and 29% on both (20 baseline runs, default "
    "settings, independent runs; DR-0058). A score, cost or latency that hardly varied in the "
    "baseline alerts far more often."
)


def _sigma_text(result: DriftResult) -> str:
    estimate = f"MR̄ / 1.128 (MR̄ {result.moving_range:.4g})"
    if result.sigma_is_smallest:
        return f"σ̂ = {result.sigma:.4g}, one case, because {estimate} is smaller"
    return f"σ̂ = {estimate.split(' (')[0]} = {result.sigma:.4g} (MR̄ {result.moving_range:.4g})"


def _alert_lines(result: DriftResult) -> list[str]:
    alert = result.alert
    if alert is None:
        return []
    label = "Alert" if alert.status == "alert" else "No alert"
    return [f"**{label}:** {escape_cell(alert.reason)}", "", _FALSE_ALARMS, ""]


def _render_pending(result: DriftPending) -> str:
    label = "**Alert:** " if result.status == "alert" else ""
    return "\n".join(
        [
            f"# Drift in {escape_cell(result.metric)}: no chart",
            "",
            f"**Data:** {escape_cell(result.label)}.",
            "",
            f"{label}{escape_cell(result.message)}",
            "",
        ]
    )


class MarkdownDriftReportWriter:
    def write(self, result: DriftResult | DriftPending, destination: Path) -> None:
        pending = isinstance(result, DriftPending)
        write_report(destination, _render_pending(result) if pending else self.render(result))

    def render(self, result: DriftResult) -> str:
        setup = result.setup
        trend = result.trend
        metric = escape_cell(result.metric)
        p_text = (
            "not available (the correction factor is not positive)"
            if trend.p_value is None
            else f"{trend.p_value:.3g}"
        )
        z_text = "not available" if trend.z is None else f"{trend.z:.3f}"
        shown = any(run.unmeasured for run in result.runs)
        capped = (
            " Each run is capped at the individuals limits before it enters the EWMA."
            if setup.cap_ewma
            else ""
        )
        lags = ", ".join(str(k) for k in trend.significant_lags) or "none"
        lines = [
            f"# Drift in {metric} across {len(result.runs)} scheduled runs",
            "",
            f"**Data:** {escape_cell(result.label)}. **Baseline:** the first "
            f"{setup.baseline_runs} runs ({_day(result.runs[0])} to "
            f"{_day(result.runs[setup.baseline_runs - 1])}). **Checked:** "
            f"{len(result.runs) - setup.baseline_runs} runs after it.",
            "",
            *_alert_lines(result),
            *plain_language_lines([reading(result)], _ABOUT),
        ]
        lines.extend(f"- **Warning:** {escape_cell(w)}" for w in result.warnings)
        if result.warnings:
            lines.append("")
        lines += [
            "## Charts",
            "",
            "| Measure | Individuals (XmR) | EWMA |",
            "|---|---|---|",
            f"| Center | {result.center:.4g} | {result.center:.4g} |",
            f"| Spread | {_sigma_text(result)} | same σ̂ |",
            f"| Limits | {result.xmr_lower:.4g} to {result.xmr_upper:.4g} (± 3σ̂) | ± "
            f"{setup.ewma_width:g}σ̂·√(λ/(2−λ)·(1−(1−λ)²ⁱ)), λ = {setup.ewma_lambda:g} |",
            f"| In-control average run length (exact limits) | {result.xmr_arl:.1f} runs | "
            f"{_arl(result.ewma_arl)} (steady-state limits; a little shorter with the "
            "time-varying limits used here, more so for small λ) |",
            "",
            "## Trend",
            "",
            "| Measure | Value |",
            "|---|---|",
            f"| Mann-Kendall S | {trend.statistic} over {trend.runs} runs |",
            f"| Serial-correlation factor (Hamed–Rao n/n*) | {trend.correction_factor:.3f}; "
            f"significant rank autocorrelation at lags: {lags} |",
            f"| z, two-sided p | {z_text}, {p_text} |",
            f"| Sen's slope | {trend.sen_slope_per_day:+.4g} {metric} per day |",
            "",
            _trend_sentence(result),
            "",
            "## Runs",
            "",
            f"| Run at | Period | Value | XmR | EWMA | EWMA limits |{' Unmeasured |' * shown}",
            f"|---|---|---:|---|---:|---|{'---:|' * shown}",
        ]
        for run in result.runs:
            lines.append(
                f"| {_day(run)} | {'baseline' if run.baseline else 'checked'} | "
                f"{run.value:.4g} | {run.xmr_beyond or ''} | {run.ewma:.4g} "
                f"{'(' + run.ewma_beyond + ')' if run.ewma_beyond else ''} | "
                f"{run.ewma_lower:.4g} to {run.ewma_upper:.4g} |"
                f"{f' {run.unmeasured} |' * shown}"
            )
        lines += ["", "## Notes", ""]
        lines.extend(f"- {escape_cell(note)}" for note in result.notes)
        lines += [
            "",
            "## Method",
            "",
            "Individuals chart with limits center ± 3·MR̄/d₂ from the baseline runs; EWMA "
            f"with exact time-varying limits and the same σ̂.{capped} In-control run lengths "
            "1/P(|Z|>3) and, for the EWMA, Brook and Evans's (1972) Markov chain with "
            "steady-state limits. "
            "Mann-Kendall's test with tie-corrected variance, inflated for serial correlation "
            "by Hamed and Rao (1998), and Sen's slope from the actual run times. See DR-0049.",
            "",
        ]
        return "\n".join(lines)
