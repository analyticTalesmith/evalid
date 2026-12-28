"""Holm step-down adjustment, checked against statsmodels (DR-0006, DR-0008)."""

import pytest

from evalid.statistics.multiplicity import holm_adjusted
from oracles import holm_adjusted as reference_holm

FAMILIES = [
    [0.01],
    [0.01, 0.04, 0.03],
    [0.5, 0.001, 0.02, 0.02, 0.9],
    [0.04, 0.04, 0.04],
    [0.3, 0.6, 0.0001, 1.0],
]


@pytest.mark.parametrize("p_values", FAMILIES)
def test_holm_matches_statsmodels(p_values: list[float]) -> None:
    assert holm_adjusted(tuple(p_values)) == pytest.approx(reference_holm(p_values), abs=1e-12)


def test_holm_keeps_input_order_and_never_exceeds_one() -> None:
    adjusted = holm_adjusted((0.9, 0.01, 0.6))

    assert adjusted[1] == pytest.approx(0.03)
    assert max(adjusted) <= 1.0
    assert adjusted[0] >= adjusted[1]


def test_holm_of_no_tests_is_empty() -> None:
    assert holm_adjusted(()) == ()
