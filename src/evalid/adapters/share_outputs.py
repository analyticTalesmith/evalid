"""The verdict badge and the pull-request comment, made from a saved result (DR-0046).

Both read an `evalid.result.v2` or v1 envelope (DR-0044), so they work the same for every command,
for the MCP server and for CI. They show only what the envelope holds: aggregate numbers,
verdicts and plain-language readings, never prompt or output text (DR-0002).
"""

import html
import json
import math
from dataclasses import dataclass
from typing import Any, cast

from evalid.adapters.json_results import READABLE_SCHEMAS, SCHEMA
from evalid.adapters.markdown_text import escape_cell
from evalid.domain.gate import GATE_RESULTS
from evalid.domain.interpretation import confidence_text

VERDICT_COLORS = {
    "improved": "#005f99",
    "equivalent": "#2e6b4f",
    "not_worse": "#2e6b4f",
    "inconclusive": "#5c5c5c",
    "worse": "#b03a12",
}
"""Badge colors, each at least 4.5:1 against white text (WCAG AA). The word is always shown,
so color is never the only signal."""

LABEL_COLOR = "#333333"
COMMENT_MARKER = "<!-- evalid:comment -->"
"""First line of every comment, so a workflow can find and update its earlier comment."""


class ShareRefused(ValueError):
    """The file is not a result a badge or comment can be made from."""


@dataclass(frozen=True, slots=True)
class GateFacts:
    name: str
    status: str
    """passed, warning or blocked (DR-0055)."""
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Facts:
    """What a badge or comment shows, read from one envelope."""

    command: str
    verdict: str | None
    estimate: str | None
    """For example "+23.3 pts [+12.1, +35.5]"; None when the result has no single estimate."""
    sample: str | None
    """For example "n=60 paired"."""
    confidence_level: float | None
    gate: GateFacts | None
    decision: str | None
    """The margin decision's explanation, for commands that make one."""
    blocked: bool = False
    """`gate` or `compare --gate` stopped the change."""


def load_result(text: str) -> dict[str, Any]:
    """Parse and check a saved envelope. Raises ShareRefused for anything else."""
    try:
        data: object = json.loads(text)
    except json.JSONDecodeError as error:
        raise ShareRefused(f"the result is not JSON ({error.msg}).") from None
    if not isinstance(data, dict):
        raise ShareRefused("the result is not a JSON object.")
    envelope = cast(dict[str, Any], data)
    if envelope.get("schema") not in READABLE_SCHEMAS:
        raise ShareRefused(f"the result is not an {SCHEMA} file from `--json`.")
    if "error" in envelope:
        raise ShareRefused("the result records a command that failed; there is nothing to share.")
    verdict = envelope.get("verdict")
    if verdict is not None and verdict not in VERDICT_COLORS:
        raise ShareRefused(f"the result's verdict {verdict!r} is not a verdict word.")
    if not isinstance(envelope.get("command"), str) or not isinstance(
        envelope.get("readings"), list
    ):
        raise ShareRefused("the result is missing its command or readings.")
    return envelope


def facts_for(envelope: dict[str, Any]) -> Facts:
    """The verdict, the headline estimate and the sample, wherever the command keeps them."""
    result = envelope.get("result")
    result = cast(dict[str, Any], result) if isinstance(result, dict) else {}
    gate: GateFacts | None = None
    if envelope["command"] == "gate":
        gate = _gate_facts(result, envelope.get("exit_code") == 0)
        result = _dict(result.get("result"))
    estimate, level, sample = _proportion_difference(result) or _mean_difference(result)
    explanation = _dict(result.get("decision")).get("explanation")
    decision = explanation if isinstance(explanation, str) else None
    verdict = envelope.get("verdict")
    command = envelope["command"]
    blocked = (gate is not None and gate.status == "blocked") or (
        command == "compare" and envelope.get("exit_code") == 1
    )
    return Facts(command, verdict, estimate, sample, level, gate, decision, blocked)


def _gate_facts(result: dict[str, Any], exited_zero: bool) -> GateFacts:
    """A result saved before gates had a status falls back to its exit code."""
    status = result.get("status")
    if not exited_zero:
        status = "blocked"
    elif status != "warning":
        status = "passed"
    reasons = cast(list[object], result.get("reasons") or [])
    name = str(_dict(result.get("config")).get("name", ""))
    return GateFacts(name, status, tuple(r for r in reasons if isinstance(r, str)))


def _headline(facts: Facts) -> str | None:
    """The word a badge leads with. A blocked change says so, whatever its comparison found."""
    if facts.blocked:
        return "blocked"
    return _verdict_text(facts.verdict) if facts.verdict else None


def _proportion_difference(
    result: dict[str, Any],
) -> tuple[str | None, float | None, str | None] | None:
    """Compare, gate and classification compare: a paired difference in proportions."""
    interval = _dict(_dict(result.get("decision")).get("interval"))
    paired = result.get("paired_count")
    if not interval or not isinstance(paired, int):
        return None
    estimate = _triple(interval, 100, 1, "pts")
    sample = f"n={paired} paired"
    count = _dict(result.get("new_errors")).get("count")
    if isinstance(count, int):
        sample += f", {count} new error{'' if count == 1 else 's'}"
    return estimate, _number(interval.get("confidence_level")), sample


def _mean_difference(result: dict[str, Any]) -> tuple[str | None, float | None, str | None]:
    """Means: a difference in the metric's own units."""
    setup = _dict(result.get("setup"))
    level = _number(setup.get("confidence_level"))
    difference = _number(result.get("difference"))
    metric = result.get("metric")
    if difference is None or not isinstance(metric, str):
        return None, level, None
    values = {"estimate": difference, "lower": result.get("lower"), "upper": result.get("upper")}
    estimate = _triple(values, 1, _decimals(values), metric)
    groups = [_dict(g) for g in cast(list[object], result.get("groups") or [])]
    sizes = [g["n"] for g in groups if isinstance(g.get("n"), int)]
    if setup.get("design") == "paired" and isinstance(result.get("units"), int):
        return estimate, level, f"n={result['units']} paired"
    if len(sizes) == 2:
        return estimate, level, f"n={sizes[0]} vs {sizes[1]}"
    return estimate, level, None


def _triple(values: dict[str, Any], scale: float, decimals: int, unit: str) -> str | None:
    estimate = _number(values.get("estimate"))
    if estimate is None:
        return None
    text = f"{estimate * scale:+.{decimals}f} {unit}"
    lower, upper = _number(values.get("lower")), _number(values.get("upper"))
    if lower is None or upper is None:
        return text
    return f"{text} [{lower * scale:+.{decimals}f}, {upper * scale:+.{decimals}f}]"


def _decimals(values: dict[str, Any]) -> int:
    """Enough decimals to show the interval's width with three significant figures."""
    numbers = [n for n in (_number(v) for v in values.values()) if n is not None and n != 0]
    if not numbers:
        return 2
    largest = max(abs(n) for n in numbers)
    return min(6, max(0, 2 - math.floor(math.log10(largest))))


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if math.isfinite(value) else None


def _dict(value: object) -> dict[str, Any]:
    return cast(dict[str, Any], value) if isinstance(value, dict) else {}


def _verdict_text(verdict: str) -> str:
    return verdict.replace("_", " ")


def render_badge_text(facts: Facts) -> str:
    """One line, for logs and READMEs: `evalid  improved  +23.3 pts [+12.1, +35.5]  n=60 paired`."""
    _require_verdict(facts)
    parts = ["evalid", _headline(facts), facts.estimate, facts.sample]
    return "  ".join(p for p in parts if p) + "\n"


def render_badge_svg(facts: Facts) -> str:
    """A flat two-part badge: `evalid` on the left, the verdict and estimate on the right."""
    verdict = _require_verdict(facts)
    word = _headline(facts) or _verdict_text(verdict)
    color = VERDICT_COLORS["worse" if word == "blocked" else verdict]
    rest = " · ".join(p for p in (facts.estimate, facts.sample) if p)
    right = f"{word} · {rest}" if rest else word
    left_width, right_width = _text_width("evalid") + 12, _text_width(right) + 16
    width = left_width + right_width
    level = (
        f", {confidence_text(facts.confidence_level)} interval" if facts.confidence_level else ""
    )
    summary = f"evalid: {right.replace(' · ', ', ')}{level}"
    attribute = html.escape(summary, quote=False).replace('"', "&quot;")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="20" '
        f'role="img" aria-label="{attribute}">\n'
        f"  <title>{html.escape(summary, quote=False)}</title>\n"
        f'  <rect width="{left_width}" height="20" fill="{LABEL_COLOR}"/>\n'
        f'  <rect x="{left_width}" width="{right_width}" height="20" '
        f'fill="{color}"/>\n'
        '  <g fill="#ffffff" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11">\n'
        f'    <text x="6" y="14">evalid</text>\n'
        f'    <text x="{left_width + 6}" y="14" textLength="{right_width - 12}" '
        f'lengthAdjust="spacingAndGlyphs"><tspan font-weight="bold">'
        f"{html.escape(word, quote=False)}</tspan>"
        f"{html.escape(right.removeprefix(word), quote=False)}</text>\n"
        "  </g>\n"
        "</svg>\n"
    )


def _text_width(text: str) -> int:
    """An estimate of the text's width at 11 px Verdana; `textLength` makes it exact."""
    return math.ceil(len(text) * 6.6)


def _require_verdict(facts: Facts) -> str:
    if facts.verdict is None:
        raise ShareRefused(
            f"the `{facts.command}` result has no verdict: a badge needs a directional "
            "comparison (compare, gate, classification compare, or means or "
            "repeated-measures with --better). Use `evalid comment` to share its readings."
        )
    return facts.verdict


def render_comment(envelope: dict[str, Any], facts: Facts) -> str:
    """A pull-request comment: the verdict first, then the estimate and the readings."""
    word = _headline(facts)
    if facts.gate is not None and facts.gate.status == "warning":
        word = "warning"
    title = f"**{word}**" if word else "no directional verdict"
    lines = [COMMENT_MARKER, f"### Evalid: {title}", ""]
    details = [f"`{_safe(facts.command)}`"]
    if facts.sample:
        details.append(_safe(facts.sample.removeprefix("n=").replace("paired", "paired cases")))
    if facts.confidence_level:
        details.append(f"{confidence_text(facts.confidence_level)} interval")
    lines += [" · ".join(details), ""]
    if facts.gate is not None:
        gate = facts.gate
        lines += [f"Gate: {_safe(gate.name)}. Gate result: {GATE_RESULTS[gate.status]}.", ""]
        lines += [f"- {_safe(reason)}" for reason in gate.reasons]
        if gate.reasons:
            lines.append("")
    if facts.verdict and (facts.gate is not None or facts.blocked):
        lines += [f"Comparison: {_verdict_text(facts.verdict)}.", ""]
    if facts.estimate:
        lines += ["| Estimate and interval |", "|---|", f"| {_cell(facts.estimate)} |", ""]
    if facts.decision:
        lines += [f"**Decision:** {_safe(facts.decision)}", ""]
    if facts.gate is None:  # a gate's are its reasons, shown above
        for warning in cast(list[object], envelope.get("warnings") or []):
            lines += [f"**Warning:** {escape_cell(str(warning))}", ""]
    for raw in cast(list[object], envelope["readings"]):
        reading = _dict(raw)
        for key, prefix in (("headline", "**Reading:** "), ("means", ""), ("does_not_mean", "")):
            text = reading.get(key)
            if isinstance(text, str) and text:
                wrapped = f"<sub>{_safe(text)}</sub>" if key == "does_not_mean" else _safe(text)
                lines += [prefix + wrapped, ""]
    version = _safe(str(envelope.get("evalid_version", "")))
    lines.append(f"<sub>evalid {version} · {_safe(envelope['schema'])}</sub>")
    return "\n".join(lines) + "\n"


def _safe(text: str) -> str:
    """Text from the data, made inert in GitHub Markdown: no HTML, no @-mentions."""
    return html.escape(text, quote=False).replace("@", "&#64;")


def _cell(text: str) -> str:
    return _safe(text).replace("|", "\\|")


def contrast_ratio(first: str, second: str) -> float:
    """The WCAG 2 contrast ratio of two `#rrggbb` colors, from 1 to 21."""
    lighter, darker = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def _luminance(color: str) -> float:
    channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
