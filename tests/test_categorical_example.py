"""The shipped categorical example gives the numbers its README documents (DR-0028)."""

from pathlib import Path

import pytest

from evalid.composition import create_categorical_service
from evalid.domain.categorical import CategoricalSetup

EXAMPLES = Path(__file__).parents[1] / "examples" / "categorical"


def test_tickets_example_matches_its_documentation() -> None:
    setup = CategoricalSetup(("baseline", "terse", "friendly"))
    result = create_categorical_service().analyze(EXAMPLES / "tickets.csv", setup)
    assert result.method == "chi-square" and result.df == 6
    assert result.statistic == pytest.approx(16.06, abs=5e-3)
    assert result.p_value == pytest.approx(0.0135, abs=5e-5)
    assert (result.cramers_v, result.v_lower, result.v_upper) == pytest.approx(
        (0.116, 0.080, 0.163), abs=5e-4
    )
    refused = result.outcomes.index("refused")
    resolved = result.outcomes.index("resolved")
    assert [g.shares[refused].count for g in result.groups] == [12, 31, 12]
    terse = result.cells[1]
    assert terse[refused].adjusted_residual == pytest.approx(3.80, abs=5e-3)
    assert terse[resolved].adjusted_residual == pytest.approx(-2.58, abs=5e-3)
    others = [
        c
        for i, row in enumerate(result.cells)
        for j, c in enumerate(row)
        if not (i == 1 and j in (refused, resolved))
    ]
    assert all(abs(c.adjusted_residual) < 2 for c in others)


def test_pilot_example_uses_the_exact_test() -> None:
    setup = CategoricalSetup(("baseline", "terse"))
    result = create_categorical_service().analyze(EXAMPLES / "pilot.csv", setup)
    assert result.method == "Fisher-Freeman-Halton exact"
    assert (result.sparse_cells, result.cells_total) == (6, 6)
    assert result.p_value == pytest.approx(1.0)
    assert result.v_upper == pytest.approx(0.354, abs=5e-4) and result.v_upper_is_floor
