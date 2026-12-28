"""Plain-language sentences shared by the Markdown report adapters."""

from evalid.domain.analysis import FailureBound
from evalid.domain.interpretation import confidence_text


def failure_bound_sentence(bound: FailureBound, outcome: str) -> str:
    """Plain-language statement of a one-sided upper bound on a failure or miss rate."""
    sentence = (
        f"{bound.failures} of {bound.trials} {outcome}. With "
        f"{confidence_text(bound.confidence_level)} confidence the true rate is at most "
        f"{bound.upper:.1%} (exact one-sided Clopper-Pearson bound)."
    )
    if bound.rule_of_three is not None:
        sentence += (
            f" Zero observed failures do not establish zero risk; the rule of three gives "
            f"about {bound.rule_of_three:.1%}."
        )
    return sentence
