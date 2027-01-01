"""Plain-language readings of results for a non-statistician (US-37, DR-0037).

A difference between two conditions is read from its interval (or an adjusted test) and a
declared direction and margin; an omnibus test across groups is read as "the groups differ" or
"inconclusive"; one classifier run is described. No reading describes a result that includes no
change as evidence of no effect.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from evalid.domain.analysis import ClassificationSummary, RateEstimate

Better = Literal["higher", "lower"]
Reading = Literal[
    "improved",
    "regressed",
    "equivalent",
    "non_inferior",
    "inconclusive",
    "higher",
    "lower",
    "borderline",
    "undefined",
    "differs",
    "described",
]


@dataclass(frozen=True, slots=True)
class Difference:
    """`subject` minus `reference` on `quantity`, with an interval."""

    subject: str
    reference: str
    quantity: str
    estimate: float
    lower: float
    upper: float
    confidence_level: float
    words: tuple[str, str] = ("better", "worse")
    """How the subject compares when it is ahead or behind, for example ("larger", "smaller")
    when the subject is itself an effect."""


@dataclass(frozen=True, slots=True)
class PlainLanguage:
    verdict: Reading
    headline: str
    means: str
    does_not_mean: str


PROMPTFOO_BETTER: dict[str, Better] = {"score": "higher", "latency": "lower", "cost": "lower"}
"""Which direction is better for each Promptfoo metric; a pass rate is always higher."""


def check_margin(margin: float | None) -> None:
    if margin is not None and not margin > 0:
        raise ValueError("--margin is the largest loss that would not matter: a positive number.")


_SCOPE = "It describes these cases; it does not show the result holds for cases unlike these."


def interpret_difference(
    difference: Difference,
    *,
    better: Better | None,
    margin: float | None,
    detected: bool | None,
    fmt: Callable[[float], str],
    undefined: bool = False,
) -> PlainLanguage:
    """Read a difference: `detected` is an adjusted test's verdict, when there is one;
    `undefined` says the test could not be made (every case differs by the same amount)."""
    d = difference
    level = f"{confidence_text(d.confidence_level)}"
    interval = f"{fmt(d.lower)} to {fmt(d.upper)}"
    excludes_zero = d.lower > 0 or d.upper < 0
    if undefined:
        return _undefined(d, fmt)
    if detected and not excludes_zero:
        return _borderline(d, interval, level)
    found = excludes_zero if detected is None else detected
    adjusted_note = (
        " The unadjusted interval excludes no change, but after adjusting for the other "
        "comparisons the difference is not detected."
        if excludes_zero and not found
        else ""
    )
    if better is None:
        return _undirected(d, found, interval, level, fmt, adjusted_note)
    sign = 1.0 if better == "higher" else -1.0
    gain_low, gain_high = sorted((sign * d.lower, sign * d.upper))
    if found and gain_low > 0:
        return PlainLanguage(
            "improved",
            f"Evidence of improvement: {d.subject} is {d.words[0]} than {d.reference} on "
            f"{d.quantity}, "
            f"by {fmt(abs(d.estimate))} ({level} interval {interval}).",
            f"The data are hard to explain without a real gain; its size is plausibly between "
            f"{fmt(gain_low)} and {fmt(gain_high)}.",
            "It does not show the gain matters in practice unless the lower end is large "
            f"enough to matter. {_SCOPE}",
        )
    if found and gain_high < 0 and not _within(gain_low, margin):
        return PlainLanguage(
            "regressed",
            f"Evidence of degradation: {d.subject} is {d.words[1]} than {d.reference} on "
            f"{d.quantity}, "
            f"by {fmt(abs(d.estimate))} ({level} interval {interval}).",
            f"The data are hard to explain without a real loss; its size is plausibly between "
            f"{fmt(-gain_high)} and {fmt(-gain_low)}.",
            f"It does not say why, or whether the loss matters for every use. {_SCOPE}",
        )
    if margin is not None and _within(gain_low, margin):
        decline = (
            " The interval also excludes no change, so there is a decline, but smaller than "
            "the margin."
            if found and gain_high < 0
            else ""
        )
        if gain_high < margin:
            return PlainLanguage(
                "equivalent",
                f"About the same: {d.subject} and {d.reference} differ on {d.quantity} by less "
                f"than the predeclared margin of {fmt(margin)} ({level} interval "
                f"{interval}).{decline}",
                "A change as large as the margin you said would matter is ruled out in both "
                "directions at this confidence level.",
                "It does not show the two are exactly the same, and it relies on the margin "
                f"having been declared before looking at the results.{adjusted_note} {_SCOPE}",
            )
        loss = f"at most {fmt(-gain_low)} worse" if gain_low < 0 else "no worse"
        return PlainLanguage(
            "non_inferior",
            f"Not worse by more than the margin: {d.subject} is {loss} than {d.reference} on "
            f"{d.quantity}, inside the predeclared margin of {fmt(margin)} "
            f"({level} interval {interval}).{decline}",
            "A loss larger than the margin you said would matter is ruled out at this "
            "confidence level.",
            f"It does not show {d.subject} is {d.words[0]}, and it relies on the margin having "
            f"been declared before looking at the results.{adjusted_note} {_SCOPE}",
        )
    worse, gain = max(0.0, -gain_low), max(0.0, gain_high)
    return PlainLanguage(
        "inconclusive",
        f"Inconclusive: a difference between {d.subject} and {d.reference} on {d.quantity} "
        f"was not detected ({level} interval {interval}).",
        f"The data are compatible with {d.subject} being up to {fmt(worse)} worse or up to "
        f"{fmt(gain)} better.",
        "This is not evidence of no effect: the interval still includes changes that may "
        "matter. Declare a margin before the run to test whether it is not worse, or add "
        f"cases to narrow the interval.{adjusted_note} {_SCOPE}",
    )


def interpret_effect_change(
    difference: Difference,
    *,
    detected: bool | None,
    fmt: Callable[[float], str],
    undefined: bool = False,
) -> PlainLanguage:
    """Read an interaction contrast: how much an effect (`quantity`) changes from `reference`
    to `subject`. It is neither an improvement nor a degradation, and no margin applies."""
    d = difference
    level = f"{confidence_text(d.confidence_level)}"
    interval = f"{fmt(d.lower)} to {fmt(d.upper)}"
    excludes_zero = d.lower > 0 or d.upper < 0
    if undefined:
        return _undefined(d, fmt)
    if detected and not excludes_zero:
        return _borderline(d, interval, level)
    if excludes_zero if detected is None else detected:
        word = "larger" if d.estimate > 0 else "smaller"
        return PlainLanguage(
            "differs",
            f"The effect differs: {d.quantity} is {fmt(abs(d.estimate))} {word} on {d.subject} "
            f"than on {d.reference} ({level} interval {interval}).",
            f"{d.subject} and {d.reference} respond differently to this change, so read its "
            "effect at each level (below) rather than one average effect.",
            "It does not say whether the change helps or hurts on either level; the readings "
            f"that follow say that. A declared margin does not apply to this difference. {_SCOPE}",
        )
    return PlainLanguage(
        "inconclusive",
        f"Inconclusive: a difference in {d.quantity} between {d.subject} and {d.reference} was "
        f"not detected ({level} interval {interval}).",
        f"The effect could be up to {fmt(max(0.0, -d.lower))} smaller or up to "
        f"{fmt(max(0.0, d.upper))} larger on {d.subject} than on {d.reference}.",
        "This is not evidence that the effect is the same on both: the interval still includes "
        f"differences that may matter. {_SCOPE}",
    )


def interpret_split(
    difference: Difference, *, test_detects: bool, test: str, fmt: Callable[[float], str]
) -> PlainLanguage:
    """Read a difference whose test and interval disagree, in either direction, as borderline.
    `test` names the test, for example "the exact McNemar test (p 0.0625)"."""
    d = difference
    level = f"{confidence_text(d.confidence_level)}"
    interval = f"{fmt(d.lower)} to {fmt(d.upper)}"
    if test_detects:
        return _borderline(d, interval, level)
    return PlainLanguage(
        "borderline",
        f"Borderline: the {level} interval for {d.subject} against {d.reference} on "
        f"{d.quantity} excludes no change ({interval}), but {test} does not detect a "
        "difference.",
        "The test and the interval are computed differently and disagree near the threshold: "
        "the direction is suggested, but the evidence is weak.",
        "It is not clear evidence of a difference in either direction; add cases to settle it. "
        f"{_SCOPE}",
    )


def figure(value: float) -> str:
    """A small statistic without rounding a non-zero value to zero."""
    if value == 0 or abs(value) >= 0.01:
        return f"{value:.2f}"
    return f"{value:.1g}"


def confidence_text(level: float) -> str:
    """A confidence level as a percentage to six significant digits, so a Bonferroni level
    such as 97.5% or 98.3333% is never shown as a whole percent."""
    return f"{level * 100:g}%"


def percent(share: float) -> str:
    """A share as a percentage without rounding a non-zero share to 0%."""
    if share == 0 or share >= 0.1:
        return f"{share:.0%}"
    return f"{share * 100:.2g}%"


def _undefined(d: Difference, fmt: Callable[[float], str]) -> PlainLanguage:
    return PlainLanguage(
        "undefined",
        f"Not tested: every case differs by exactly {fmt(d.estimate)} between {d.subject} and "
        f"{d.reference} on {d.quantity}, so the test is undefined and no p-value is given.",
        "On these cases the difference is the same for every case; there is no case-to-case "
        "variation from which to estimate uncertainty.",
        "It does not show the difference would be the same on other cases. Check that the "
        f"values are recorded correctly (for example, not copies or a constant offset). {_SCOPE}",
    )


def _borderline(d: Difference, interval: str, level: str) -> PlainLanguage:
    return PlainLanguage(
        "borderline",
        f"Borderline: the test detects a difference between {d.subject} and {d.reference} on "
        f"{d.quantity}, but the {level} interval ({interval}) still includes no change.",
        "The test and the interval are computed differently and disagree near the threshold: "
        "the direction is suggested, but its size could be close to zero.",
        "It is not clear evidence of a difference in either direction; add cases to settle it. "
        f"{_SCOPE}",
    )


def _within(gain_low: float, margin: float | None) -> bool:
    return margin is not None and gain_low > -margin


def _undirected(
    d: Difference,
    found: bool,
    interval: str,
    level: str,
    fmt: Callable[[float], str],
    adjusted_note: str,
) -> PlainLanguage:
    direction_unknown = (
        "Whether higher is better was not declared; declare --better higher or --better "
        "lower to read this as an improvement or a degradation."
    )
    if found:
        word: Reading = "higher" if d.estimate > 0 else "lower"
        return PlainLanguage(
            word,
            f"{d.subject} is {word} than {d.reference} on {d.quantity}, by "
            f"{fmt(abs(d.estimate))} ({level} interval {interval}).",
            "The data are hard to explain without a real difference in this direction.",
            f"{direction_unknown} {_SCOPE}",
        )
    return PlainLanguage(
        "inconclusive",
        f"Inconclusive: a difference between {d.subject} and {d.reference} on {d.quantity} "
        f"was not detected ({level} interval {interval}).",
        f"The data are compatible with a difference anywhere from {fmt(d.lower)} to "
        f"{fmt(d.upper)}.",
        "This is not evidence of no effect: the interval still includes differences that may "
        f"matter.{adjusted_note} {direction_unknown} {_SCOPE}",
    )


def interpret_omnibus(
    *,
    groups: str,
    quantity: str,
    detected: bool,
    effect: str,
    largest: str | None,
    detail: str,
) -> PlainLanguage:
    """Read an omnibus test across groups: whether `groups` differ in `quantity`.

    `effect` gives the effect size, its interval and the test; `largest` says how large an
    undetected difference could still be (None when the method cannot say); `detail` points to
    where a detected difference lies.
    """
    if detected:
        return PlainLanguage(
            "differs",
            f"Evidence that {groups} differ in {quantity} ({effect}).",
            f"The data are hard to explain without a real difference in {quantity} between at "
            f"least two of the groups. {detail}".rstrip(),
            "It does not say which groups differ from which, by how much each pair differs, or "
            "that the difference matters in practice. Pairs chosen before the results can be "
            "compared with an adjustment for their number; pairs picked from this table are "
            f"post hoc. {_SCOPE}",
        )
    room = (
        f"{largest}."
        if largest is not None
        else "The data are too few to say how large a difference they still allow."
    )
    return PlainLanguage(
        "inconclusive",
        f"Inconclusive: a difference in {quantity} between {groups} was not detected ({effect}).",
        room,
        "This is not evidence of no difference between the groups: the data still allow "
        f"differences that may matter. Add units to narrow the interval. {_SCOPE}",
    )


def interpret_classifier(summary: ClassificationSummary, alpha: float) -> PlainLanguage:
    """Describe one classifier run: accuracy against always predicting the most common class,
    the class it misses most (or, for a binary task, sensitivity and specificity), and the
    reject option and open set when declared."""
    level = f"{confidence_text(summary.confidence_level)}"
    accuracy = summary.accuracy
    p = f"exact one-sided test, p {summary.accuracy_above_nir_p:.3g}"
    if summary.accuracy_above_nir_p < alpha:
        baseline = f" The data show it beats that baseline ({p})."
    elif accuracy.estimate is not None and accuracy.estimate < summary.no_information_rate:
        baseline = " It scores below that baseline."
    else:
        baseline = f" It is not shown to beat that baseline ({p})."
    headline = (
        f"Accuracy is {_rate(accuracy, level)} on {accuracy.total} cases; always predicting the "
        f"most common class would score {summary.no_information_rate:.1%}.{baseline}"
    )
    means = [_class_sentence(summary, level)]
    if summary.reject is not None:
        reject = summary.reject
        means.append(
            f"It answers {_rate(reject.coverage, level)} of cases (coverage) and is correct on "
            f"{_rate(reject.selective_accuracy, level)} of those it answers."
        )
    if summary.open_set is not None:
        unknown = summary.design.unknown_label
        detection = summary.open_set.detection
        means.append(
            f"There are no {unknown} cases, so detection of unknown requests is not measured."
            if detection.estimate is None
            else f"It flags {_rate(detection, level)} of the {unknown} cases as unknown."
        )
    return PlainLanguage(
        "described",
        headline,
        " ".join(sentence for sentence in means if sentence),
        "Accuracy counts every case equally, so a rare class can fail while accuracy stays "
        "high: read the per-class table before relying on it. It does not compare this "
        "classifier with another; classification compare on the same cases does. "
        f"{_SCOPE}",
    )


def _class_sentence(summary: ClassificationSummary, level: str) -> str:
    by_label = {item.metrics.label: item for item in summary.classes}
    positive = summary.design.positive
    if summary.design.task == "binary" and positive is not None:
        item = by_label[positive]
        caught = (
            f"There are no {positive} cases, so sensitivity is not measured."
            if item.sensitivity.estimate is None
            else f"It catches {_rate(item.sensitivity, level)} of {positive} cases (sensitivity)."
        )
        passed = (
            f"There are no cases other than {positive}, so specificity is not measured."
            if item.specificity.estimate is None
            else f"It does not predict {positive} for {_rate(item.specificity, level)} of the "
            "other cases (specificity)."
        )
        return f"{caught} {passed}"
    rated = [
        (item.metrics.label, item.sensitivity, item.sensitivity.estimate)
        for item in summary.classes
        if item.sensitivity.estimate is not None
    ]
    if len(rated) < 2:
        return (
            "Fewer than two declared classes have reference cases, so the classes cannot be "
            "compared with each other."
        )
    lowest = min(value for _, _, value in rated)
    highest = max(value for _, _, value in rated)
    if lowest == highest:
        return f"It finds every class's cases at the same rate, {lowest:.1%}."
    worst = [(label, rate) for label, rate, value in rated if value == lowest]
    best = next(label for label, _, value in rated if value == highest)
    if len(worst) > 1:
        names = ", ".join(label for label, _ in worst)
        return (
            f"It misses {names} most often, finding {lowest:.1%} of each class's cases, against "
            f"{highest:.1%} for {best}."
        )
    label, rate = worst[0]
    return (
        f"It misses {label} most often: it finds {_rate(rate, level)} of those cases, against "
        f"{highest:.1%} for {best}."
    )


def _rate(rate: RateEstimate, level: str) -> str:
    if rate.estimate is None:
        return "an undefined share (no cases)"
    if rate.lower is None or rate.upper is None:
        return f"{rate.estimate:.1%}"
    return f"{rate.estimate:.1%} ({level} interval {rate.lower:.1%} to {rate.upper:.1%})"
